"""The first activity of an account (by hand, from the phone or from Garmin) gets ONE short festejo: «¡Tus primeros 3.4 km!».
It is an item of `celebraciones.hoy` ({id: "primera:<day>", tipo: "primera", fecha, km}) so the site's festejo queue and its «seen» memory per account
(`celebra_hoy.js`) do the rest. It exists only while the whole history of the account is from today or yesterday: somebody who brings old history at once
(Apple Health, Health Connect, a Garmin backfill) or already had activities never gets it, and the first one having no distance (a gym session) is no festejo.
Only the person's own data.json; never breaks it."""
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .modelos import ActividadManual, DatoGarmin

log = logging.getLogger("ahi.primera")

DIAS = 1   # the first activity is celebrated while it is from today or yesterday (the same window as the other festejos)


def _garmin_day(text) -> date | None:
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def de(db: Session, uid: int, hoy: date) -> dict | None:
    """The festejo item, or None."""
    try:
        desde = hoy - timedelta(days=DIAS)
        c = DatoGarmin.contenido
        inicio = c["startTimeLocal"].as_string()
        # one cheap read first: any activity older than the window (the common case) means this account is past its first one
        if db.scalar(select(ActividadManual.id).where(ActividadManual.usuario_id == uid, ActividadManual.oculta.is_(False), ActividadManual.fecha < desde).limit(1)):
            return None
        if db.scalar(select(DatoGarmin.id).where(DatoGarmin.usuario_id == uid, DatoGarmin.tipo == "actividad", inicio < desde.isoformat()).limit(1)):
            return None
        todas: list[tuple[date, str, float]] = []   # (day, start for ordering, km)
        for fecha, inicio_utc, dist, id_ in db.execute(select(ActividadManual.fecha, ActividadManual.inicio, ActividadManual.distancia_m, ActividadManual.id).where(
                ActividadManual.usuario_id == uid, ActividadManual.oculta.is_(False))):
            todas.append((fecha, f"{(inicio_utc or datetime.min).isoformat()}{id_:09d}", (dist or 0) / 1000))
        for texto, dist in db.execute(select(inicio, c["distance"].as_float()).where(DatoGarmin.usuario_id == uid, DatoGarmin.tipo == "actividad")):
            dia = _garmin_day(texto)
            if dia is not None:
                todas.append((dia, str(texto), (dist or 0) / 1000))
        if not todas:
            return None
        primera = min(todas, key=lambda x: (x[0], x[1]))
        if primera[0] < desde or primera[0] > hoy or primera[2] <= 0:
            return None
        return {"id": f"primera:{primera[0].isoformat()}", "tipo": "primera", "fecha": primera[0].isoformat(), "km": round(primera[2], 2)}
    except Exception:   # noqa: BLE001 - Hoy works without this festejo
        log.exception("celebraciones.primera de usuario %s", uid)
        db.rollback()
        return None
