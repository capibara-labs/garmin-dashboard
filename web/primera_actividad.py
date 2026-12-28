"""The first activity of an account (by hand or from the phone) gets ONE short festejo: «¡Tus primeros 3.4 km!».
It is an item of `celebraciones.hoy` ({id: "primera:<day>", tipo: "primera", fecha, km}) so the site's festejo queue and its «seen» memory per account
(`celebra_hoy.js`) do the rest. It exists only while the whole history of the account is from today or yesterday: somebody who brings old history at once
(Apple Health, Health Connect) or already had activities never gets it, and the first one having no distance (a gym session) is no festejo.
Only the person's own data.json; never breaks it."""
import logging
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from . import manual

log = logging.getLogger("ahi.primera")

DIAS = 1   # the first activity is celebrated while it is from today or yesterday (the same window as the other festejos)


def de(db: Session, uid: int, hoy: date, a_mano: list | None = None, garmin: bool = False) -> dict | None:
    """The festejo item, or None. `a_mano`: the visible non-Garmin rows if the caller already read them (then they cost no query);
    `garmin`: the person has activities of the Garmin tube. Runs on every data.json: with the rows given it reads nothing."""
    try:
        desde = hoy - timedelta(days=DIAS)
        if garmin:   # accounts with activities of the old Garmin tube are past their first one (nobody new gets the tube)
            return None
        filas = manual.de_persona(db, uid) if a_mano is None else a_mano
        if any(f.fecha < desde for f in filas):   # the common case: this account is past its first one
            return None
        todas: list[tuple[date, str, float]] = [   # (day, start for ordering, km)
            (f.fecha, f"{(f.inicio or datetime.min).isoformat()}{f.id:09d}", (f.distancia_m or 0) / 1000) for f in filas]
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
