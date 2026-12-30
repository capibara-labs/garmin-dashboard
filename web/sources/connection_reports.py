"""`POST /api/app/conexion/estado`: where the «connect» path of a phone stands (docs/PLAN_CONECTAR.md section 6), so a failure can
be debugged without asking the person. Keeps one row per change of case; answers with the newest run that the server has of the
chosen source and of every known one (docs/PLAN_ARBOL.md section 5). Nothing personal is stored: no distance, exact time, route, heart rate or activity names (the body is a whitelist)."""
import json
import re
from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import auth
from ..app_nativa import _dueno, _error, _sin_sesion
from ..deps import cuerpo, get_db
from ..modelos import ActividadManual, ConnectionReport, Usuario
from . import apps, dedupe

router = APIRouter()

# The cases of apps/shared/connection_cases.json (tests/test_connection_reports.py compares them; the server image has no apps/).
CASES = ("choose", "incompatible", "health_unsupported", "health_missing", "app_missing", "step1", "step2", "connect_failed",
         "permission_denied", "permission_distance", "checking", "waiting", "waiting_unconfirmed", "ran_not_seen", "other_app",
         "distance_only", "run_without_distance", "ready", "on_the_way", "stuck_offline", "stuck_unknown", "stuck_server", "account",
         "arrived", "arrived_not_counted", "background_off", "old", "connect_health")
RETIRED_CASES = ("other_app",)   # no new app sends them; older versions still do
ARRIVED_CASES = ("arrived", "arrived_not_counted", "background_off", "old")
GOOD_CASES = ("checking", "waiting", "waiting_unconfirmed", "on_the_way", "ready", "arrived", "old")   # nothing for anybody to fix
NO_PERMISSION_CASES = ("connect_health", "choose", "incompatible",
                       "health_unsupported", "health_missing", "app_missing", "step1", "step2", "permission_denied")
PLATFORMS = ("android", "ios")
LINKS = ("off", "assumed", "ok", "live", "broken")
REASONS = ("cambio", "corri", "prueba", "abrir")

MAX_BYTES = 8 * 1024
PER_HOUR = 120   # reports of one account
KEPT_ROWS = 60
KEPT_DAYS = 180
MAX_MINUTES = 10_000_000
MAX_HISTORY = 20
MAX_TREE = 15

_CODE = re.compile(r"[A-Za-z0-9_.:$-]{1,80}")   # codes and class names: a message (with spaces) never gets in
_SOURCE = re.compile(r"[a-z_]{1,20}")


def _text(v, limit=80) -> str | None:
    if isinstance(v, bool) or not isinstance(v, (str, int, float)):
        return None
    s = str(v)[:limit]
    return s if s and s.isprintable() else None   # NUL and friends would break the JSON column


def _code(v) -> str | None:
    s = str(v) if isinstance(v, (str, int)) and not isinstance(v, bool) else ""
    return s if _CODE.fullmatch(s) else None


def _flag(v) -> bool | None:
    if isinstance(v, bool):
        return v
    return {"si": True, "no": False}.get(v) if isinstance(v, str) else None


def _count(v) -> int | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= MAX_MINUTES:
        return None
    return int(v)


def _texts(v, size: int, limit: int) -> list[str] | None:
    if not isinstance(v, list):
        return None
    return [s for x in v[:size] if (s := _text(x, limit))]


def _object(fields: dict):
    def read(v):
        if not isinstance(v, dict):
            return None
        out = {k: check(v[k]) for k, check in fields.items() if k in v}
        return {k: x for k, x in out.items() if x is not None} or None
    return read


def _tree(v) -> list[str] | None:
    """`["garmin:arrived", ...]`, one code per source of the tree; anything that is not a known pair is dropped."""
    if not isinstance(v, list):
        return None
    pairs = [(x, x.partition(":")) for x in v[:MAX_TREE] if isinstance(x, str)]
    return [x for x, (source, _, case) in pairs if source in apps.SOURCES and case in CASES] or None


_DATA = _object({
    "app": _text, "sistema": _text, "android": _text, "ios": _text, "marca": _text, "modelo": _text,
    "health": _code, "instalada": _flag, "permisos": lambda v: _texts(v, 20, 40), "segundo_plano": _flag, "conectada": _flag,
    "dijo_listo_hace_min": _count, "conectada_hace_min": _count, "ultimo_ok_hace_min": _count, "ultimo_error": _code, "servidor": _code,
    "lectura": _object({"entrenos": _count, "apps": lambda v: _texts(v, 10, 100), "solo_distancia": _flag}),
    "nueva": _object({"hace_min": _count, "sin_distancia": _flag, "despues_de_conectar": _flag}),
    "excepcion": _code, "arbol": _tree,
})


def _history(v) -> list | None:
    """`[[seconds_ago, case]]`; a bad entry is dropped."""
    if not isinstance(v, list):
        return None
    out = [[_count(p[0]), p[1]] for p in v[:MAX_HISTORY]
           if isinstance(p, list) and len(p) == 2 and _count(p[0]) is not None and isinstance(p[1], str) and p[1] in CASES]
    return out or None


def _one_of(v, allowed) -> str | None:
    return v if isinstance(v, str) and v in allowed else None


def read_body(body) -> dict | None:
    """The row to store, or None when the platform or the case is unknown. Everything else is dropped when it is not understood."""
    if not isinstance(body, dict):
        return None
    platform, case = _one_of(body.get("plataforma"), PLATFORMS), _one_of(body.get("caso"), CASES)
    if platform is None or case is None:
        return None
    chosen = body.get("elegida")
    return {"plataforma": platform, "caso": case,
            "elegida": chosen if isinstance(chosen, str) and _SOURCE.fullmatch(chosen) else None,
            "primero": _one_of(body.get("primero"), LINKS), "segundo": _one_of(body.get("segundo"), LINKS),
            "motivo": _one_of(body.get("motivo"), REASONS), "datos": _DATA(body.get("datos")), "linea": _history(body.get("linea"))}


def record(db: Session, user_id: int, report: dict, now: datetime) -> None:
    """A new row when the case of this platform and source changed, else one more time on the last one; then the old ones go."""
    last = db.scalar(select(ConnectionReport).where(
        ConnectionReport.usuario_id == user_id, ConnectionReport.plataforma == report["plataforma"],
        ConnectionReport.elegida == report["elegida"])   # `== None` renders as IS NULL
        .order_by(ConnectionReport.ultima.desc(), ConnectionReport.id.desc()).limit(1))
    if last is not None and last.caso == report["caso"]:
        for k, v in report.items():
            setattr(last, k, v)
        last.veces, last.ultima = last.veces + 1, now
    else:
        db.add(ConnectionReport(usuario_id=user_id, veces=1, creado=now, ultima=now, **report))
    db.flush()
    mine = ConnectionReport.usuario_id == user_id
    db.execute(sa.delete(ConnectionReport).where(mine, ConnectionReport.ultima < now - timedelta(days=KEPT_DAYS)))
    extra = db.scalars(select(ConnectionReport.id).where(mine).order_by(ConnectionReport.ultima.desc(), ConnectionReport.id.desc())
                       .offset(KEPT_ROWS)).all()
    if extra:
        db.execute(sa.delete(ConnectionReport).where(ConnectionReport.id.in_(extra)))


def _summary(db: Session, row: ActividadManual, now: datetime) -> dict:
    counts = not row.oculta or dedupe.is_old_copy_twin(db, row)
    return {"app": row.app, "km": round((row.distancia_m or 0) / 1000, 2), "duracion_s": row.duracion_s,
            "hace_min": max(0, int((now - (row.fin or row.inicio)).total_seconds() // 60)),
            "cuenta": counts, "motivo": None if counts else dedupe.reason(row) or "duplicada"}


SAME_END = timedelta(minutes=2)   # the phone rounds the age of its run to minutes


def name_unnamed_run(db: Session, user_id: int, report: dict, now: datetime) -> None:
    """Runs saved before we kept the app that wrote them have no `app`, so they prove no source. When the phone says which app its newest run
    is from, the one unnamed row that ended at that same minute gets its source. Does not commit."""
    chosen, age = report["elegida"], ((report["datos"] or {}).get("nueva") or {}).get("hace_min")
    if chosen not in apps.PREFIXES or age is None:
        return
    ended = now - timedelta(minutes=age)
    found = db.scalars(select(ActividadManual).where(
        ActividadManual.usuario_id == user_id, ActividadManual.origen == ("hc" if report["plataforma"] == "android" else "apple"),
        ActividadManual.tipo.in_(("correr", "caminar")), ActividadManual.app.is_(None),
        ActividadManual.fin.between(ended - SAME_END, ended + SAME_END)).limit(2)).all()
    if len(found) == 1:
        found[0].app = apps.PREFIXES[chosen][0]


def arrivals(db: Session, user_id: int, report: dict, now: datetime) -> tuple[dict | None, list[dict]]:
    """The newest phone run or walk that the server has, the proof that a whole path works: of the chosen source (or None) and of
    each known source, newest first."""
    chosen, platform = report["elegida"], report["plataforma"]
    tree = (report["datos"] or {}).get("arbol", [])
    preferred = {chosen, *(code.partition(":")[0] for code in tree)}
    found = db.execute(select(ActividadManual.id, ActividadManual.app).where(
        ActividadManual.usuario_id == user_id, ActividadManual.origen.in_(("hc", "apple")),
        ActividadManual.tipo.in_(("correr", "caminar")), ActividadManual.app.is_not(None))
        .order_by(ActividadManual.inicio.desc(), ActividadManual.id.desc()))
    of_chosen, newest = None, {}
    for ident, app in found:
        if of_chosen is None and chosen in apps.SOURCES and apps.is_from(app, chosen):
            of_chosen = ident
        for source in apps.owners(app, platform, preferred):
            newest.setdefault(source, ident)
    wanted = {of_chosen, *newest.values()} - {None}
    rows = {r.id: r for r in db.scalars(select(ActividadManual).where(ActividadManual.id.in_(wanted)))} if wanted else {}
    arrived = None if of_chosen is None else _summary(db, rows[of_chosen], now)
    return arrived, [{"fuente": source, **_summary(db, rows[ident], now)} for source, ident in newest.items()]


@router.post("/api/app/conexion/estado")
def report_state(request: Request, db=Depends(get_db)):
    """Session required; the connection key is not read: the most common failures happen before there is one."""
    u = _dueno(request, db)
    if u is None:
        return _sin_sesion()
    limit = request.app.state.__dict__.setdefault("connection_report_limit", auth.LimitePorIp(tope=PER_HOUR))
    if not limit.permite(f"u{u.id}"):
        return _error(429)
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        return _error(413)
    raw = cuerpo(request)
    if len(raw) > MAX_BYTES:
        return _error(413)
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        return _error()
    report = read_body(body)
    if report is None:
        return JSONResponse({"error": "caso"}, status_code=422)
    now = request.app.state.reloj().astimezone(timezone.utc).replace(tzinfo=None)
    record(db, u.id, report, now)
    name_unnamed_run(db, u.id, report, now)
    db.commit()
    arrived, sources = arrivals(db, u.id, report, now)
    return {"ok": True, "llegada": arrived, "fuentes": sources}


def of_person(db: Session, user_id: int) -> list[ConnectionReport]:
    """Oldest first."""
    return list(db.scalars(select(ConnectionReport).where(ConnectionReport.usuario_id == user_id)
                           .order_by(ConnectionReport.ultima, ConnectionReport.id)))


def as_dict(r: ConnectionReport) -> dict:
    return {"plataforma": r.plataforma, "elegida": r.elegida, "caso": r.caso, "primero": r.primero, "segundo": r.segundo,
            "motivo": r.motivo, "veces": r.veces, "primera": r.creado.isoformat(timespec="seconds"),
            "ultima": r.ultima.isoformat(timespec="seconds"), "datos": r.datos, "linea": r.linea}


def person_lines(db: Session, user_id: int, since: datetime, case: str | None = None) -> list[str]:
    """One JSON line per stored row of one person, oldest first (`web.cli conexiones --cuenta`)."""
    return [json.dumps(as_dict(r), ensure_ascii=False) for r in of_person(db, user_id)
            if r.ultima >= since and (case is None or r.caso == case)]


def summary_lines(db: Session, since: datetime, case: str | None = None) -> list[str]:
    """Counts by source and platform and who is stuck where, by account number only (`web.cli conexiones`). Test, deleted and
    merged accounts are left out."""
    people = {i for i, mail in db.execute(select(Usuario.id, Usuario.correo).where(Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
              if not auth.es_correo_prueba(mail)}
    rows = db.execute(select(ConnectionReport.usuario_id, ConnectionReport.plataforma, ConnectionReport.elegida, ConnectionReport.caso)
                      .where(ConnectionReport.ultima >= since).order_by(ConnectionReport.ultima, ConnectionReport.id)).all()
    funnel: dict[tuple, list[set]] = {}
    latest: dict[int, tuple] = {}
    for uid, platform, source, found in rows:
        if uid not in people:
            continue
        latest[uid] = (platform, source, found)
        if source is None:
            continue
        chose, allowed, arrived = funnel.setdefault((source, platform), [set(), set(), set()])
        chose.add(uid)
        if found not in NO_PERMISSION_CASES:
            allowed.add(uid)
        if found in ARRIVED_CASES:
            arrived.add(uid)
    if case is not None:
        return [f"#{uid} {platform} {source or '-'} {found}" for uid, (platform, source, found) in sorted(latest.items()) if found == case]
    out = [f"{source} {platform}: chose={len(c)} permission={len(a)} arrived={len(r)}" for (source, platform), (c, a, r) in sorted(funnel.items())]
    stuck: dict[str, list[int]] = {}
    for uid, (_, _, found) in sorted(latest.items()):
        if found not in GOOD_CASES:
            stuck.setdefault(found, []).append(uid)
    out += [f"stuck {found}: {len(ids)} ({' '.join(f'#{i}' for i in ids)})" for found, ids in sorted(stuck.items(), key=lambda x: -len(x[1]))]
    return out
