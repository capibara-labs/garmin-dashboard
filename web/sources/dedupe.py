"""One duplicate rule for every automatic source (phone GPS ▶ button, Health Connect, Apple Health) and the Garmin tube.
Two activities are the same one when they overlap more than half of the shorter. Garmin always wins; among phone rows the one with
heart rate wins, then hc/apple beat the ▶ button, then the earliest id. Rows of the same origin count too (two apps writing the same
run to Apple Health / Health Connect, e.g. the Workout app and adidas Running); hand-typed rows are never touched. Losers get `oculta`; nothing is ever deleted.
What cannot be believed (`not_credible`: impossible pace, over 10 km typed by hand, or on foot with no heart rate and not from a running app) is hidden the same way: accepted,
never counted."""
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard.metricas import salida as mt_salida

from .. import hora, manual
from . import apps
from ..modelos import ActividadManual, DatoGarmin, RutaSalida, ahora

OVERLAP = 0.5   # more than half of the shorter activity inside the other = the same activity
PHONE_ORIGINS = ("app", "hc", "apple")
TYPED = "HKWasUserEntered"   # Apple Health: the person typed the workout (asked for in `config.extras`)
ON_FOOT = ("correr", "caminar", "senderismo")
MIN_KM_PACE_CHECK = 1.0   # a short sprint can be legitimately fast: the pace rule only looks at 1 km or more


def impossible_pace(row: ActividadManual) -> bool:
    """True when a phone-source run/walk cannot be real (the manual form's hard stop: same threshold). It stays stored but hidden."""
    if not row.distancia_m or row.distancia_m < MIN_KM_PACE_CHECK * 1000:
        return False
    datos = {"tipo": row.tipo, "distancia_m": row.distancia_m, "duracion_s": row.duracion_s}
    return manual.imposible(datos) is not None


def no_pulse(row: ActividadManual) -> bool:
    """True for the one reason that is the person's to fix: a phone run/walk/hike over the manual limit that came with no heart rate.
    Runs written by a running app (web/sources/apps.py) are recorded with the phone alone and are not held to it."""
    if row.origen not in ("hc", "apple") or not row.distancia_m or (row.extras or {}).get(TYPED) or apps.is_running_app(row.app):
        return False
    return row.tipo in ON_FOOT and row.fc_prom is None and row.distancia_m > manual.MAX_KM_A_MANO * 1000


def reason(row: ActividadManual) -> str | None:
    """Why a row cannot be believed: «ritmo», «a_mano», «sin_pulso» or None (the codes of the connection report)."""
    if impossible_pace(row):
        return "ritmo"
    if row.origen not in ("hc", "apple") or not row.distancia_m:
        return None
    if no_pulse(row):
        return "sin_pulso"
    return "a_mano" if (row.extras or {}).get(TYPED) and row.distancia_m > manual.MAX_KM_A_MANO * 1000 else None


def not_credible(row: ActividadManual) -> bool:
    """True when a phone-source activity must not count: a made-up upload could finish a whole group route with one run (security sweep, 2026-12-27).
    The pace rule, and the limit of the manual form for what nothing vouches for: Apple Health says a person typed it, or a run/walk with no heart rate
    and not written by a running app (every watch brings it; a phone alone does not, so up to the limit it counts). When the heart rate arrives later, the row is shown again.
    The app's own GPS outings (`app`) carry their route, so only the pace rule applies to them."""
    return reason(row) is not None


def _same(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Symmetric: a short outing inside a long run counts, whichever of the two is the short one."""
    return max(mt_salida.fraccion_encimada(a_start, a_end, b_start, b_end),
               mt_salida.fraccion_encimada(b_start, b_end, a_start, a_end)) > OVERLAP


def _priority(row: ActividadManual) -> tuple:
    return (row.fc_prom is None, row.origen == "app", row.id)


def _garmin_intervals(db: Session, user_id: int, since) -> list[tuple[datetime, datetime]]:
    """Garmin activities as local-naive intervals (the tube whitelist carries only `startTimeLocal`, no GMT start)."""
    c = DatoGarmin.contenido
    start = c["startTimeLocal"].as_string()
    out = []
    for ini, dur in db.execute(select(start, c["duration"].as_float()).where(
            DatoGarmin.usuario_id == user_id, DatoGarmin.tipo == "actividad", start >= (since - timedelta(days=1)).isoformat())):
        try:
            a = datetime.fromisoformat(str(ini).replace(" ", "T")[:19])
        except ValueError:
            continue
        if dur and dur > 0:
            out.append((a, a + timedelta(seconds=dur)))
    return out


def _is_duplicate(r: ActividadManual, rows: list, garmin: list, outing_zone: dict) -> bool:
    """Overlaps a Garmin activity, or a credible phone row that wins by priority (never counts the credibility of `r` itself)."""
    zone = r.zona or (outing_zone.get(r.id) or {}).get("zona") or "UTC"
    local_start = hora.local(r.inicio, zone).replace(tzinfo=None)
    local_end = hora.local(r.fin, zone).replace(tzinfo=None)
    return any(_same(local_start, local_end, a, b) for a, b in garmin) or any(
        o.id != r.id and not not_credible(o) and _same(r.inicio, r.fin, o.inicio, o.fin) and _priority(o) < _priority(r) for o in rows)


def is_old_copy_twin(db: Session, row: ActividadManual) -> bool:
    """A believable hidden row whose run already counts through the person's old GitHub copy: for its owner it does count."""
    return bool(row.oculta and not not_credible(row) and _is_duplicate(row, [], _garmin_intervals(db, row.usuario_id, row.fecha), {}))


def _phone_rows(db: Session, user_id: int) -> list:
    return list(db.scalars(select(ActividadManual).where(
        ActividadManual.usuario_id == user_id, ActividadManual.origen.in_(PHONE_ORIGINS),
        ActividadManual.inicio.is_not(None), ActividadManual.fin.is_not(None))))


def no_pulse_rows(db: Session, user_id: int, since=None) -> list[ActividadManual]:
    """The rows hidden ONLY for lacking a heart rate (not a duplicate, not an impossible pace), newest first: what the owner is told about.
    `since`: a date; older rows are left out."""
    asked = [ActividadManual.usuario_id == user_id, ActividadManual.oculta.is_(True), ActividadManual.fc_prom.is_(None),
             ActividadManual.origen.in_(("hc", "apple")), ActividadManual.distancia_m > manual.MAX_KM_A_MANO * 1000]
    if since is not None:
        asked.append(ActividadManual.fecha >= since)
    if db.scalar(select(ActividadManual.id).where(*asked).limit(1)) is None:   # the common case, on every data.json: one small read
        return []
    rows = _phone_rows(db, user_id)
    candidates = [r for r in rows if no_pulse(r) and not impossible_pace(r) and (since is None or r.fecha >= since)]
    if not candidates:
        return []
    outing_zone = dict(db.execute(select(RutaSalida.actividad_id, RutaSalida.resumen).where(RutaSalida.actividad_id.in_([r.id for r in rows]))).all())
    garmin = _garmin_intervals(db, user_id, min(r.fecha for r in rows))
    return sorted((r for r in candidates if not _is_duplicate(r, rows, garmin, outing_zone)), key=lambda r: (r.fecha, r.id), reverse=True)


def hide_duplicates(db: Session, user_id: int) -> None:
    """Set `oculta` on the losing phone rows and clear it on rows that stopped being duplicates. Commits only if something changed."""
    rows = _phone_rows(db, user_id)
    if not rows:
        return
    outing_zone = dict(db.execute(select(RutaSalida.actividad_id, RutaSalida.resumen).where(RutaSalida.actividad_id.in_([r.id for r in rows]))).all())
    garmin = _garmin_intervals(db, user_id, min(r.fecha for r in rows))
    changed = False
    for r in rows:
        duplicate = not_credible(r) or _is_duplicate(r, rows, garmin, outing_zone)
        if duplicate != r.oculta:
            r.oculta, r.actualizada, changed = duplicate, ahora(), True   # `actualizada` changes the data.json fingerprint
    if changed:
        db.commit()
