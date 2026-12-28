"""`ui.sin_pulso`: tells the OWNER (never the group, never a coach) about a phone run/walk that did not count because it came with no heart rate.
The rule itself lives in `web/sources/dedupe.py` (`no_pulse`) and does not change; this only says it out loud, without the limit and without how to get
around it. Python decides the rows (plain text); the site paints them with a ✕ (`/avisos/ocultar`, fingerprint = the listed rows). It goes away on its own
when the pulse arrives (the row counts again), and after `DAYS` days. Never breaks the data.json."""
import hashlib
import logging
from datetime import date, timedelta

from sqlalchemy.orm import Session

from dashboard import i18n, unidades

from .sources import dedupe

log = logging.getLogger("ahi.sin_pulso")

ID_AVISO = "sin_pulso"
DAYS = 30   # older ones are left alone
MAXIMO = 3


def de(db: Session, uid: int, hoy: date, idioma: str, unidad: str = "km") -> dict | None:
    """{filas: [text], mas: text | None, huella} or None."""
    try:
        rows = dedupe.no_pulse_rows(db, uid, since=hoy - timedelta(days=DAYS))
        if not rows:
            return None
        textos = [i18n.t(f"sin_pulso.{r.tipo}", idioma, km=unidades.text(r.distancia_m / 1000, unidad), u=unidades.label(unidad)) for r in rows[:MAXIMO]]
        extra = len(rows) - MAXIMO
        huella = hashlib.sha1("|".join(str(r.id) for r in rows).encode()).hexdigest()[:16]
        return {"filas": textos, "mas": i18n.t("viaje.novedades_mas", idioma, n=extra) if extra > 0 else None, "huella": huella}
    except Exception:   # noqa: BLE001 - Hoy works without this card
        log.exception("ui.sin_pulso de usuario %s", uid)
        db.rollback()
        return None
