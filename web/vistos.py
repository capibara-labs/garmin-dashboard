"""What a person already saw, remembered on the account and not on the phone (docs/PLAN_POSTALES_Y_RESUMEN.md, sections 4 and 5).

A key starts with its family: `c:` celebration cards and `p:` postcards of Hoy (both deleted after `KEEP_DAYS`), `m:` last km seen on the map,
`h:` last km seen on the Hoy card, `v:` things found by tapping the map, `i:` loose flags. `primera` never changes, `cerrada` is never removed
and the last `valor` wins. Only the person themself reads or writes them; never the coach."""
import json
import re
from datetime import date, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import hora
from .atleta import crudo_de
from .deps import actual, formulario, get_db
from .modelos import Visto, ahora

# `v:` keys carry the name of the thing as the screen shows it (accents, spaces, «¡!»), so word characters are Unicode here
KEY = re.compile(r"[cpmhvi]:[\w :#|./¡!'’(),-]{1,97}")
MAX_CHANGES = 50
MAX_VALUE = 60
MAX_ROWS = 800   # per person
KEEP_DAYS = 60   # `c:` and `p:` older than this are deleted: Python sends no celebration more than a few days old
SHORT_LIVED = sa.or_(Visto.clave.startswith("c:", autoescape=True), Visto.clave.startswith("p:", autoescape=True))
UPLOADED = "i:subido"   # the phone already sent what it remembered before the account did
_NO_CACHE = {"Cache-Control": "no-store"}

router = APIRouter()


def de(db: Session, uid: int) -> dict:
    """`ui.vistos`: {subido, marcas: {key: [first day, closed day|None, value|None]}}, without the `v:` keys (they go in GET /api/viaje)."""
    rows = db.execute(sa.select(Visto.clave, Visto.primera, Visto.cerrada, Visto.valor)
                      .where(Visto.usuario_id == uid, ~Visto.clave.startswith("v:", autoescape=True)).order_by(Visto.id)).all()
    marks = {k: [first.isoformat(), closed.isoformat() if closed else None, value] for k, first, closed, value in rows}
    return {"subido": UPLOADED in marks, "marcas": marks}


def encontradas(db: Session, uid: int) -> list[str]:
    """The things found on the maps, as `<country>|<name>` (the `v:` keys without their family)."""
    keys = db.scalars(sa.select(Visto.clave).where(Visto.usuario_id == uid, Visto.clave.startswith("v:", autoescape=True)).order_by(Visto.id))
    return [k[2:] for k in keys]


def limpiar(db: Session, uid: int, hoy: date) -> None:
    """Deletes the person's cards and postcards first seen more than `KEEP_DAYS` days ago. No commit."""
    db.execute(sa.delete(Visto).where(Visto.usuario_id == uid, SHORT_LIVED, Visto.primera < hoy - timedelta(days=KEEP_DAYS)))


def _row(db: Session, uid: int, key: str, first: date) -> Visto:
    """A new row; if another phone created it at the same moment, that one."""
    try:
        with db.begin_nested():
            row = Visto(usuario_id=uid, clave=key, primera=first, actualizado=ahora())
            db.add(row)
        return row
    except IntegrityError:
        return db.scalars(sa.select(Visto).where(Visto.usuario_id == uid, Visto.clave == key)).one()


def _cap(db: Session, uid: int) -> None:
    """Keeps at most `MAX_ROWS` rows: the oldest cards and postcards go first; if that is not enough, the newest of the rest."""
    for which, order in ((SHORT_LIVED, (Visto.primera, Visto.id)), (Visto.clave != UPLOADED, (Visto.id.desc(),))):
        excess = db.scalar(sa.select(sa.func.count()).select_from(Visto).where(Visto.usuario_id == uid)) - MAX_ROWS
        if excess <= 0:
            return
        ids = db.scalars(sa.select(Visto.id).where(Visto.usuario_id == uid, which).order_by(*order).limit(excess)).all()
        db.execute(sa.delete(Visto).where(Visto.id.in_(ids)))


def anotar(db: Session, uid: int, cambios: list[dict], hoy: date) -> None:
    """Applies `cambios` ([{k, cerrada?, valor?}], already validated) on the person's local day `hoy`. Sending the same twice changes nothing."""
    limpiar(db, uid, hoy)
    rows = {r.clave: r for r in db.scalars(sa.select(Visto).where(Visto.usuario_id == uid, Visto.clave.in_({c["k"] for c in cambios})))}
    for change in cambios:
        row = rows.get(change["k"])
        if row is None:
            row = rows[change["k"]] = _row(db, uid, change["k"], hoy)
        if change.get("cerrada") and row.cerrada is None:
            row.cerrada = hoy
        if change.get("valor") is not None:
            row.valor = change["valor"]
        row.actualizado = ahora()
    db.flush()
    _cap(db, uid)
    db.commit()


def fusionar(db: Session, queda: int, absorbida: int) -> None:
    """Merging two accounts: what either one saw is seen by the one that stays (oldest `primera`, any `cerrada`). No commit."""
    mine = {r.clave: r for r in db.scalars(sa.select(Visto).where(Visto.usuario_id == queda))}
    for other in db.scalars(sa.select(Visto).where(Visto.usuario_id == absorbida).order_by(Visto.id)).all():
        row = mine.get(other.clave)
        if row is None:
            db.add(Visto(usuario_id=queda, clave=other.clave, primera=other.primera, cerrada=other.cerrada, valor=other.valor,
                         actualizado=other.actualizado))
            continue
        row.primera = min(row.primera, other.primera)
        row.cerrada = row.cerrada or other.cerrada
        row.valor = row.valor if row.valor is not None else other.valor
    db.flush()
    _cap(db, queda)


def _changes(text: str) -> list[dict] | None:
    """The `cambios` field: a JSON list of 1 to `MAX_CHANGES` changes; None if anything in it is wrong."""
    try:
        changes = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(changes, list) or not 1 <= len(changes) <= MAX_CHANGES:
        return None
    for change in changes:
        if not isinstance(change, dict) or not isinstance(change.get("k"), str) or not KEY.fullmatch(change["k"]):
            return None
        if change.get("cerrada") not in (None, True):
            return None
        value = change.get("valor")
        # a value that looks like a link would make the whole data.json fail its white list
        if value is not None and not (isinstance(value, str) and len(value) <= MAX_VALUE and value.isprintable() and not value.startswith("http")):
            return None
    return changes


@router.post("/api/vistos")
def guardar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """Notes what the person saw (`cambios` = JSON list of {k, cerrada?, valor?}). 422 if the list or any item is wrong."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_NO_CACHE)
    changes = _changes(str(form.get("cambios") or ""))
    if changes is None:
        return JSONResponse({"error": "cambios"}, status_code=422, headers=_NO_CACHE)
    anotar(db, usuario.id, changes, hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario)))
    return JSONResponse({"ok": True}, headers=_NO_CACHE)
