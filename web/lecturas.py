"""Per-request reads: what one request asks for twice (or asks for in pieces) is asked once.

The database is far from the server, so every query is a round trip: the cost of a request is its number of queries, not what they do.
`recordar(db, clave, calcular)` keeps the answer in `db.info` (the session lives one request) and forgets everything the moment this session
writes (flush, commit, rollback or a bulk insert/update/delete), so a read after a write always sees the write. Only reads whose answer is
immutable data for the rest of the request (no ORM object is handed out that a caller may then change) belong here, except `sellos_de`, whose
objects are the session's own (the same ones a second query would return).
"""
from __future__ import annotations

from sqlalchemy import event, select
from sqlalchemy.orm import Session

CLAVE = "lecturas_peticion"
ESCRIBIO = "lecturas_escribio"   # the session wrote something since it began: its commit is not a no-op


def _alinear(db: Session) -> None:
    """What a query would do first (autoflush): pending changes reach the database, and so the memo forgets what they changed."""
    if db.autoflush and (db.new or db.dirty or db.deleted):
        db.flush()


def recordar(db: Session, clave, calcular):
    _alinear(db)
    memo = db.info.setdefault(CLAVE, {})
    if clave not in memo:
        valor = calcular()
        db.info.setdefault(CLAVE, {})[clave] = valor   # `calcular` may have written (and so cleared the memo): store after it
        return valor
    return memo[clave]


def olvidar(db: Session) -> None:
    db.info.pop(CLAVE, None)


def _escribio(db: Session) -> None:
    db.info[ESCRIBIO] = True
    olvidar(db)


@event.listens_for(Session, "after_flush")
def _tras_flush(db, _contexto):
    _escribio(db)


@event.listens_for(Session, "after_rollback")
def _tras_rollback(db):
    olvidar(db)


@event.listens_for(Session, "after_transaction_end")
def _tras_transaccion(db, transaccion):
    if transaccion.parent is None:   # the real transaction ended (a savepoint released inside it does not make its writes durable)
        db.info.pop(ESCRIBIO, None)
        olvidar(db)


@event.listens_for(Session, "do_orm_execute")
def _tras_ejecutar(estado):
    if estado.is_insert or estado.is_update or estado.is_delete:
        _escribio(estado.session)


def confirmar(db: Session) -> None:
    """`db.commit()` only if this session wrote something (or has something pending): a read that changed nothing does not pay the round trip."""
    if db.info.get(ESCRIBIO) or db.new or db.dirty or db.deleted:
        db.commit()


# --- reads shared by several modules of a request ---------------------------------------------------------------------------------

def lugares_cruzados(db: Session, uids) -> dict[int, list[tuple]]:
    """{uid: [(pais, lugar, primera fecha)]} of the places each person crossed, in every zone: one query for the people not read yet.
    Sorted by (pais, lugar), the order the grouped queries of the callers came out in."""
    from .modelos import PasoLugar
    from sqlalchemy import func
    uids = sorted(set(uids))
    _alinear(db)
    while True:
        leidos = db.info.setdefault(CLAVE, {}).setdefault("lugares_cruzados", {})
        faltan = [u for u in uids if u not in leidos]
        if not faltan:
            return {u: leidos[u] for u in uids}
        por: dict[int, list] = {u: [] for u in faltan}
        for uid, pais, lugar, fecha in db.execute(select(PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar, func.min(PasoLugar.fecha)).where(
                PasoLugar.usuario_id.in_(faltan)).group_by(PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar).order_by(
                PasoLugar.usuario_id, PasoLugar.pais, PasoLugar.lugar)):
            por[uid].append((pais, lugar, fecha))
        db.info.setdefault(CLAVE, {}).setdefault("lugares_cruzados", {}).update(por)   # (a flush during the query would have emptied the memo: the loop reads again)


def sellos_de(db: Session, uid: int) -> list:
    """All the stamps of a person, oldest first (the same objects any query of them returns)."""
    from .modelos import Sello
    return recordar(db, ("sellos", uid), lambda: list(db.scalars(select(Sello).where(Sello.usuario_id == uid).order_by(Sello.fecha, Sello.id))))


def premios_con_fecha(db: Session, uids) -> dict[int, list[tuple]]:
    """{uid: [(zona, clave, eleccion, fecha)]} of the prizes of each person: one query for the people not read yet (callers filter in Python)."""
    from .modelos import Premio
    uids = sorted(set(uids))
    _alinear(db)
    while True:
        leidos = db.info.setdefault(CLAVE, {}).setdefault("premios", {})
        faltan = [u for u in uids if u not in leidos]
        if not faltan:
            return {u: leidos[u] for u in uids}
        por: dict[int, list] = {u: [] for u in faltan}
        for uid, zona, clave, eleccion, fecha in db.execute(select(Premio.usuario_id, Premio.zona, Premio.clave, Premio.eleccion, Premio.fecha).where(
                Premio.usuario_id.in_(faltan)).order_by(Premio.id)):
            por[uid].append((zona, clave, eleccion, fecha))
        db.info.setdefault(CLAVE, {}).setdefault("premios", {}).update(por)


def premios_de(db: Session, uids) -> dict[int, list[tuple]]:
    """{uid: [(zona, clave, eleccion)]}: `premios_con_fecha` without the day (the same read)."""
    return {uid: [x[:3] for x in filas] for uid, filas in premios_con_fecha(db, uids).items()}


def tramos_de_persona(db: Session, uid: int) -> list[tuple]:
    """[(grupo_id or None, ruta, km_ruta, day it opened (or began), id)] of every tramo of a person, by id: what the passport asks in two pieces."""
    from sqlalchemy import func
    from .modelos import Viaje, ViajeTramo
    return recordar(db, ("tramos_persona", uid), lambda: [tuple(f) for f in db.execute(
        select(Viaje.grupo_id, ViajeTramo.ruta, ViajeTramo.km_ruta, func.coalesce(ViajeTramo.abierto, ViajeTramo.desde), ViajeTramo.id)
        .select_from(ViajeTramo).outerjoin(Viaje, Viaje.id == ViajeTramo.viaje_id).where(ViajeTramo.usuario_id == uid).order_by(ViajeTramo.id))])


def json_con_huella(request, datos, headers: dict):
    """The JSON answer with an `ETag` (hash of its exact bytes: everything that changes the answer changes it, language, units and day
    included). A phone that already holds that version (`If-None-Match`) gets a 304 with no body. The whole answer is computed either way:
    this saves the download and the repaint, not the queries."""
    import hashlib
    from fastapi.responses import JSONResponse, Response
    cuerpo = JSONResponse(datos).body
    etag = '"' + hashlib.sha256(cuerpo).hexdigest()[:16] + '"'
    # a proxy that compresses (Cloudflare) turns the tag into a weak one, `W/"..."`: the same version all the same
    if request.headers.get("if-none-match", "").strip().removeprefix("W/") == etag:
        return Response(status_code=304, headers={**headers, "ETag": etag})
    return Response(cuerpo, media_type="application/json", headers={**headers, "ETag": etag})
