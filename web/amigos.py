"""Friends: requests, friendships and the people lists (docs/PLAN_AMIGOS_PERFIL.md).

ONE row per pair in `amistades` (`a_id < b_id`). All the rules live here; the screen only paints what these functions decide.
`relacion` is always seen from the person who asks: yo | amigo | pidio (they asked me) | enviada (I asked) | ninguna.
A «not now» is silent: the asker keeps seeing «enviada» (here, in search and in every list) and nothing tells them otherwise."""
import logging
from datetime import datetime, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import avisos, grupos, invitaciones_persona, permisos, perfil
from .deps import actual, formulario, get_db, settings as get_settings
from .moderation.hidden import blocked_with, hidden_for
from .modelos import Amistad, ChatLeido, ChatMensaje, Grupo, MiembroGrupo, Usuario, ahora

log = logging.getLogger("web.amigos")
router = APIRouter()

MAX_AMIGOS = 60
MAX_PEDIDOS_DIA = 20
DIAS_SIN_REPETIR = 30      # after a silent «not now» the asker cannot ask again for this long
MAX_SUGERIDAS = 20

YO, AMIGO, PIDIO, ENVIADA, NINGUNA = "yo", "amigo", "pidio", "enviada", "ninguna"


def par(a: int, b: int) -> tuple[int, int]:
    """The key of a pair: always the same order."""
    return (a, b) if a < b else (b, a)


def _viva(u: Usuario | None) -> bool:
    return u is not None and u.borrado is None and u.fusionada_en is None and u.suspendido is None


def _en_plazo(fila: Amistad, yo_id: int, ahora_: datetime) -> bool:
    """The asker's side of a silent «not now» whose 30 days (counted from the original decline) are still running."""
    return fila.pidio_id == yo_id and fila.respondida is not None and fila.respondida > ahora_ - timedelta(days=DIAS_SIN_REPETIR)


def _silenciada(fila: Amistad, yo_id: int, ahora_: datetime) -> bool:
    """A «not now» I received from the other person, seen from the asker's side: still counts as «sent» for 30 days."""
    return fila.estado == "rechazada" and _en_plazo(fila, yo_id, ahora_)


def relacion_de_fila(fila: Amistad | None, yo_id: int, ahora_: datetime | None = None) -> str:
    """Relation of `yo_id` with the other person of that row (None = no row)."""
    if fila is None:
        return NINGUNA
    if fila.estado == "aceptada":
        return AMIGO
    if fila.estado == "pendiente":
        return ENVIADA if fila.pidio_id == yo_id else PIDIO
    return ENVIADA if _silenciada(fila, yo_id, ahora_ or ahora()) else NINGUNA


def relaciones(db: Session, yo_id: int, ids) -> dict[int, str]:
    """{id: relacion} for many people with one query (the search and the lists use it: no query per person)."""
    ids = set(ids)
    out = {i: NINGUNA for i in ids}
    if yo_id in out:
        out[yo_id] = YO
    otros = ids - {yo_id}
    if not otros:
        return out
    ahora_ = ahora()
    filas = db.scalars(select(Amistad).where(or_(and_(Amistad.a_id == yo_id, Amistad.b_id.in_(otros)),
                                                 and_(Amistad.b_id == yo_id, Amistad.a_id.in_(otros)))))
    for f in filas:
        out[f.b_id if f.a_id == yo_id else f.a_id] = relacion_de_fila(f, yo_id, ahora_)
    return out


def relacion(db: Session, yo_id: int, otro_id: int) -> str:
    return relaciones(db, yo_id, [otro_id])[otro_id]


def _fila(db: Session, a: int, b: int, bloquear: bool = False) -> Amistad | None:
    q = select(Amistad).where(Amistad.a_id == a, Amistad.b_id == b)
    if bloquear:
        q = q.with_for_update()
    return db.scalar(q)


def cuantos_amigos(db: Session, uid: int) -> int:
    return db.scalar(select(sa.func.count()).select_from(Amistad).where(
        Amistad.estado == "aceptada", or_(Amistad.a_id == uid, Amistad.b_id == uid))) or 0


class Rechazo(Exception):
    """A request that cannot go on; `status` and `codigo` are what the API answers."""
    def __init__(self, status: int, codigo: str):
        super().__init__(codigo)
        self.status, self.codigo = status, codigo


def _puede_pedirse(db: Session, yo: Usuario, objetivo: Usuario | None) -> bool:
    """Who can be asked: whoever the search would let find (`invitable`) or whoever shares a group; never blocked or gone."""
    if objetivo is None or objetivo.id == yo.id or not _viva(objetivo):
        return False
    if objetivo.id in blocked_with(db, yo.id) or objetivo.id in hidden_for(db, yo.id).people:
        return False
    return invitaciones_persona.invitable(db, yo, objetivo) or permisos.mismo_grupo(db, yo, objetivo.id)


def _aceptar_fila(db: Session, fila: Amistad, quien_acepta: int) -> bool:
    """pendiente -> aceptada once, even if two requests race (conditional update). Checks the cap of BOTH people.
    Returns False when somebody else already moved the row."""
    otro = fila.a_id if fila.b_id == quien_acepta else fila.b_id
    if cuantos_amigos(db, quien_acepta) >= MAX_AMIGOS:
        raise Rechazo(409, "lleno")
    if cuantos_amigos(db, otro) >= MAX_AMIGOS:
        raise Rechazo(409, "lleno_otro")
    hecho = db.execute(sa.update(Amistad).where(Amistad.id == fila.id, Amistad.estado == "pendiente")
                       .values(estado="aceptada", respondida=ahora()))
    db.refresh(fila)
    return hecho.rowcount == 1


def pedir(db: Session, yo: Usuario, uid: int) -> tuple[str, Amistad | None, str | None]:
    """Asks `uid` to be friends. Returns (relacion, fila, aviso): `aviso` is «pidio» or «acepto» when a push is due. Commits nothing.
    Raises Rechazo (404 not found, 429 daily limit, 409 full)."""
    objetivo = db.get(Usuario, uid)
    if not _puede_pedirse(db, yo, objetivo):
        raise Rechazo(404, "no_encontrado")
    a, b = par(yo.id, uid)
    ahora_ = ahora()
    fila = _fila(db, a, b, bloquear=True)
    if fila is None:
        if cuantos_amigos(db, yo.id) >= MAX_AMIGOS:
            raise Rechazo(409, "lleno")
        if _pedidos_hoy(db, yo.id, ahora_) >= MAX_PEDIDOS_DIA:
            raise Rechazo(429, "limite")
        try:
            with db.begin_nested():   # two people asking at once: the unique pair makes one insert fail, that one reads the winner
                fila = Amistad(a_id=a, b_id=b, pidio_id=yo.id, estado="pendiente", creada=ahora_)
                db.add(fila)
                db.flush()
            return ENVIADA, fila, "pidio"
        except IntegrityError:
            fila = _fila(db, a, b)
    if fila.estado == "aceptada":
        return AMIGO, fila, None
    if fila.estado == "pendiente":
        if fila.pidio_id == yo.id:
            return ENVIADA, fila, None   # idempotent: asking twice changes nothing
        if _aceptar_fila(db, fila, yo.id):   # the other already asked me: asking back is accepting
            return AMIGO, fila, "acepto"
        return relacion_de_fila(fila, yo.id), fila, None
    if _silenciada(fila, yo.id, ahora_):
        return ENVIADA, fila, None   # silent «not now»: looks like any sent request and sends nothing
    if fila.estado == "retenida" and _en_plazo(fila, yo.id, ahora_):
        fila.estado = "rechazada"    # cancelled and asked again inside the 30 days: back to «sent», the original decline date keeps counting
        return ENVIADA, fila, None
    if cuantos_amigos(db, yo.id) >= MAX_AMIGOS:
        raise Rechazo(409, "lleno")
    if _pedidos_hoy(db, yo.id, ahora_) >= MAX_PEDIDOS_DIA:
        raise Rechazo(429, "limite")
    db.execute(sa.update(Amistad).where(Amistad.id == fila.id).values(estado="pendiente", pidio_id=yo.id, creada=ahora_, respondida=None))
    db.refresh(fila)
    return ENVIADA, fila, "pidio"


def _pedidos_hoy(db: Session, uid: int, ahora_: datetime) -> int:
    return db.scalar(select(sa.func.count()).select_from(Amistad).where(
        Amistad.pidio_id == uid, Amistad.creada > ahora_ - timedelta(days=1))) or 0


def _mi_fila(db: Session, yo: Usuario, uid: int) -> Amistad | None:
    if uid == yo.id:
        return None
    return _fila(db, *par(yo.id, uid), bloquear=True)


def cancelar(db: Session, yo: Usuario, uid: int) -> str:
    """Takes back my request. One that got a silent «not now» looks cancelled from outside but keeps the lock («retenida», same decline date),
    so cancelling and asking again cannot skip the 30 days."""
    fila = _mi_fila(db, yo, uid)
    if fila is None or fila.pidio_id != yo.id or fila.estado not in ("pendiente", "rechazada"):
        raise Rechazo(404, "no_encontrado")
    if fila.estado == "rechazada":
        fila.estado = "retenida"
    else:
        fila.estado, fila.respondida = "terminada", None
    return NINGUNA


def aceptar(db: Session, yo: Usuario, uid: int) -> str:
    fila = _mi_fila(db, yo, uid)
    if fila is None or fila.estado != "pendiente" or fila.pidio_id == yo.id or not _viva(db.get(Usuario, uid)):
        raise Rechazo(404, "no_encontrado")
    if not _aceptar_fila(db, fila, yo.id):
        raise Rechazo(404, "no_encontrado")
    return AMIGO


def rechazar(db: Session, yo: Usuario, uid: int) -> str:
    """Silent «not now»: nobody is told."""
    fila = _mi_fila(db, yo, uid)
    if fila is None or fila.estado != "pendiente" or fila.pidio_id == yo.id:
        raise Rechazo(404, "no_encontrado")
    fila.estado, fila.respondida = "rechazada", ahora()
    return NINGUNA


def quitar(db: Session, yo: Usuario, uid: int) -> str:
    """Unfriend, without telling. The conversation stays in its row and comes back if they become friends again."""
    fila = _mi_fila(db, yo, uid)
    if fila is None or fila.estado != "aceptada":
        raise Rechazo(404, "no_encontrado")
    fila.estado, fila.respondida = "terminada", None
    return NINGUNA


def terminar_con(db: Session, yo_id: int, otro_id: int) -> None:
    """Blocking ends the friendship and cancels any request between the two (unblocking does not bring them back). Commits nothing."""
    a, b = par(yo_id, otro_id)
    pair = and_(Amistad.a_id == a, Amistad.b_id == b)
    db.execute(sa.update(Amistad).where(pair, Amistad.estado.in_(("aceptada", "pendiente"))).values(estado="terminada", respondida=None))
    # a silent «not now» keeps its lock (and its date) through a block and an unblock: the asker cannot skip the 30 days that way
    db.execute(sa.update(Amistad).where(pair, Amistad.estado == "rechazada").values(estado="retenida"))


# --- lists ---

def _persona(u: Usuario, fotos: dict[int, str]) -> dict:
    return {"id": u.id, "usuario": u.usuario, "nombre": grupos.nombre_de(u), "foto": fotos.get(u.id)}


def _fotos_visibles(db: Session, yo: Usuario, ids) -> dict[int, str]:
    """Photos only of whom `yo` can already see socially (the photo route checks the same rule): a group mate keeps theirs while a
    request waits; somebody who shares no group shows initials."""
    ver = permisos.ve_social(db, yo, ids)
    return perfil.urls_foto(db, list(ver))


def _sugeridas(db: Session, yo: Usuario, excluir: set[int]) -> list[tuple[Usuario, str]]:
    """People from my groups who are not yet in any of my lists, each with the first group name they share (one query)."""
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == yo.id)
    filas = db.execute(
        select(Usuario, Grupo.nombre).join(MiembroGrupo, MiembroGrupo.usuario_id == Usuario.id).join(Grupo, Grupo.id == MiembroGrupo.grupo_id)
        .where(MiembroGrupo.grupo_id.in_(mios), Usuario.id != yo.id, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None),
               Usuario.suspendido.is_(None), Usuario.id.not_in(excluir | {yo.id}), Grupo.directo.is_(False))
        .order_by(Usuario.id, Grupo.nombre)).all()
    vistos: dict[int, tuple[Usuario, str]] = {}
    for u, nombre_grupo in filas:
        vistos.setdefault(u.id, (u, nombre_grupo))
    return list(vistos.values())[:MAX_SUGERIDAS]


def lista(db: Session, yo: Usuario) -> dict:
    """The «Amigos» screen: friends, requests received, requests sent (silent declines included) and suggestions from my groups."""
    ocultos = hidden_for(db, yo.id).people | blocked_with(db, yo.id)
    ahora_ = ahora()
    filas = db.execute(select(Amistad, Usuario).join(Usuario, Usuario.id == sa.case((Amistad.a_id == yo.id, Amistad.b_id), else_=Amistad.a_id))
                       .where(or_(Amistad.a_id == yo.id, Amistad.b_id == yo.id), Amistad.estado != "terminada",
                              Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None), Usuario.suspendido.is_(None))).all()
    amigos, recibidas, enviadas, tratadas = [], [], [], set()
    for f, u in filas:
        tratadas.add(u.id)
        if u.id in ocultos:
            continue
        r = relacion_de_fila(f, yo.id, ahora_)
        {AMIGO: amigos, PIDIO: recibidas, ENVIADA: enviadas}.get(r, []).append((f, u))
    sugeridas = _sugeridas(db, yo, tratadas | ocultos)
    fotos = _fotos_visibles(db, yo, [u.id for _, u in [*amigos, *recibidas, *enviadas]] + [u.id for u, _ in sugeridas])
    por_nombre = lambda par_: grupos.nombre_de(par_[1]).lower()   # noqa: E731
    return {"amigos": [{**_persona(u, fotos), "chat": f.chat_id, "rumbo": None} for f, u in sorted(amigos, key=por_nombre)],
            "solicitudes": [_persona(u, fotos) for _, u in sorted(recibidas, key=lambda x: x[0].creada, reverse=True)],
            "enviadas": [_persona(u, fotos) for _, u in sorted(enviadas, key=lambda x: x[0].creada, reverse=True)],
            "sugeridas": [{**_persona(u, fotos), "grupo": g} for u, g in sugeridas],
            "max": MAX_AMIGOS}


# --- direct conversations (the messages themselves are web/chat.py's) ---

def otra_persona_del_chat(db: Session, yo: Usuario, chat_id: int) -> Usuario | None:
    """The other person of the direct conversation `chat_id`, or None when `yo` may not enter it: the container must be a direct one, be the
    `chat_id` of an ACCEPTED friendship that includes `yo`, and both accounts must be alive with no block in either direction."""
    if not _viva(yo):
        return None
    fila = db.scalar(select(Amistad).join(Grupo, Grupo.id == Amistad.chat_id)
                     .where(Amistad.chat_id == chat_id, Amistad.estado == "aceptada", Grupo.directo.is_(True),
                            or_(Amistad.a_id == yo.id, Amistad.b_id == yo.id)))
    if fila is None:
        return None
    otro = db.get(Usuario, fila.b_id if fila.a_id == yo.id else fila.a_id)
    if not _viva(otro) or otro.id in blocked_with(db, yo.id):
        return None
    return otro


def abrir_chat(db: Session, yo: Usuario, uid: int) -> int:
    """The container id of my conversation with the friend `uid`; created the first time (one per pair, even if both open it at once).
    Raises Rechazo(404) unless they are accepted friends, alive and with no block. Commits nothing."""
    otro = db.get(Usuario, uid)
    fila = _fila(db, *par(yo.id, uid), bloquear=True) if uid != yo.id else None
    if fila is None or fila.estado != "aceptada" or not _viva(otro) or not _viva(yo) or uid in blocked_with(db, yo.id):
        raise Rechazo(404, "no_encontrado")
    if fila.chat_id is None:
        g = Grupo(nombre="", directo=True)
        db.add(g)
        db.flush()
        puesto = db.execute(sa.update(Amistad).where(Amistad.id == fila.id, Amistad.chat_id.is_(None)).values(chat_id=g.id))
        if puesto.rowcount != 1:   # the other person opened it first: theirs stays, mine goes
            db.execute(sa.delete(Grupo).where(Grupo.id == g.id))
        db.refresh(fila)
    return fila.chat_id


# --- account deletion and merge ---

def borrar_de_persona(db: Session, uid: int) -> None:
    """Account deletion: every friendship and request of the person goes, and so do their direct conversations (with no friendship row
    nobody could open them: messages, reactions, read marks and photos go like those of a deleted group)."""
    cond = or_(Amistad.a_id == uid, Amistad.b_id == uid)
    chats = list(db.scalars(select(Amistad.chat_id).where(cond, Amistad.chat_id.is_not(None))))
    db.execute(sa.delete(Amistad).where(cond))
    for gid in chats:
        grupos._borrar_grupo(db, gid)


def fusionar_cuentas(db: Session, queda_id: int, absorbida_id: int) -> None:
    """Merge: the friendships of the absorbed account pass to the one that stays, without duplicates and never with oneself.
    The accepted one wins; if both have a conversation with the same person, the messages go to one container. Commits nothing."""
    filas = db.scalars(select(Amistad).where(or_(Amistad.a_id == absorbida_id, Amistad.b_id == absorbida_id)).order_by(Amistad.id)).all()
    for f in filas:
        otro = f.b_id if f.a_id == absorbida_id else f.a_id
        if otro == queda_id:   # the two accounts were friends of each other: that is oneself now
            _soltar_chat(db, f)
            db.delete(f)
            continue
        a, b = par(queda_id, otro)
        existente = _fila(db, a, b)
        if existente is None:
            f.a_id, f.b_id = a, b
            if f.pidio_id == absorbida_id:
                f.pidio_id = queda_id
            _pasar_leido(db, f.chat_id, absorbida_id, queda_id)
            db.flush()
            continue
        if f.estado == "aceptada" and existente.estado != "aceptada":
            existente.estado, existente.respondida = "aceptada", f.respondida or ahora()
        if f.chat_id is not None:
            if existente.chat_id is None:
                existente.chat_id = f.chat_id
                _pasar_leido(db, f.chat_id, absorbida_id, queda_id)
            elif existente.chat_id != f.chat_id:   # two conversations of the same pair: everything goes to the one that stays
                viejo = f.chat_id
                f.chat_id = None
                db.flush()
                _juntar_chats(db, viejo, existente.chat_id, queda_id, absorbida_id, otro)
        db.delete(f)
    db.flush()


def _soltar_chat(db: Session, f: Amistad) -> None:
    """A friendship that disappears (the two merged accounts were friends) takes its conversation with it: nobody could open it again."""
    gid, f.chat_id = f.chat_id, None
    db.flush()
    if gid is not None:
        grupos._borrar_grupo(db, gid)


def _pasar_leido(db: Session, chat_id: int | None, absorbida_id: int, queda_id: int) -> None:
    """The read mark of the absorbed person in a conversation that stays passes to the account that stays."""
    if chat_id is not None:
        db.execute(sa.update(ChatLeido).where(ChatLeido.grupo_id == chat_id, ChatLeido.usuario_id == absorbida_id)
                   .values(usuario_id=queda_id))


def _primer_sin_leer(db: Session, gid: int, mios: set[int], marca: int) -> int | None:
    """Id of the oldest message of others that the reader (any of `mios`) had not read in the container (None: nothing pending)."""
    return db.scalar(select(sa.func.min(ChatMensaje.id)).where(
        ChatMensaje.grupo_id == gid, ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False), ChatMensaje.id > marca,
        sa.or_(ChatMensaje.autor_id.is_(None), ChatMensaje.autor_id.not_in(mios))))


def _juntar_chats(db: Session, viejo: int, nuevo: int, queda_id: int, absorbida_id: int, otro_id: int) -> None:
    """Moves the messages of the container `viejo` into `nuevo` and deletes `viejo`. Ids do not change, so reactions and quoted replies stay
    right; photos keep their stored folder (`foto_clave` becomes «<viejo>/<key>»); a pinned message passes if `nuevo` had none; each person's
    read mark becomes «everything before the oldest message still unread in either container» and the mute stays if either had it."""
    for uid_viejo, uid_nuevo, mios in ((absorbida_id, queda_id, {queda_id, absorbida_id}), (otro_id, otro_id, {otro_id})):
        filas = {f.grupo_id: f for f in db.scalars(select(ChatLeido).where(
            ChatLeido.grupo_id.in_((viejo, nuevo)), ChatLeido.usuario_id.in_((uid_viejo, uid_nuevo))))
            if f.usuario_id == (uid_viejo if f.grupo_id == viejo else uid_nuevo)}
        marcas = {g: (filas[g].ultimo_id if g in filas else 0) for g in (viejo, nuevo)}
        pendientes = [i for i in (_primer_sin_leer(db, g, mios, marcas[g]) for g in (viejo, nuevo)) if i is not None]
        ultimo = min(pendientes) - 1 if pendientes else max(marcas.values())
        if not filas:
            continue
        silenciado = any(f.silenciado for f in filas.values())
        visto = max((f.visto for f in filas.values() if f.visto is not None), default=None)
        destino = filas.get(nuevo)
        if destino is None:
            destino = ChatLeido(grupo_id=nuevo, usuario_id=uid_nuevo)
            db.add(destino)
        destino.ultimo_id, destino.silenciado, destino.visto = ultimo, silenciado or None, visto
    db.execute(sa.update(ChatMensaje).where(ChatMensaje.grupo_id == viejo, ChatMensaje.foto_clave.is_not(None), ~ChatMensaje.foto_clave.contains("/"))
               .values(foto_clave=sa.literal(f"{viejo}/") + ChatMensaje.foto_clave))
    db.execute(sa.update(ChatMensaje).where(ChatMensaje.grupo_id == viejo).values(grupo_id=nuevo))
    pin = db.scalar(select(Grupo.chat_fijado).where(Grupo.id == viejo))
    if pin is not None:
        db.execute(sa.update(Grupo).where(Grupo.id == nuevo, Grupo.chat_fijado.is_(None)).values(chat_fijado=pin))
    db.execute(sa.delete(ChatLeido).where(ChatLeido.grupo_id == viejo))
    db.flush()
    db.execute(sa.delete(Grupo).where(Grupo.id == viejo, Grupo.directo.is_(True)))


# --- routes ---

def _json(codigo: str, status: int) -> JSONResponse:
    return JSONResponse({"error": codigo}, status_code=status)


@router.get("/api/amigos")
def api_lista(usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    return lista(db, usuario)


def _accion(accion: str, uid: int, request: Request, usuario, db: Session, settings) -> JSONResponse:
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    aviso = fila = None
    try:
        if accion == "pedir":
            rel, fila, aviso = pedir(db, usuario, uid)
        else:
            rel = {"cancelar": cancelar, "aceptar": aceptar, "rechazar": rechazar, "quitar": quitar}[accion](db, usuario, uid)
            if accion == "aceptar":
                aviso = "acepto"
        db.commit()
    except Rechazo as e:
        db.rollback()
        return _json(e.codigo, e.status)
    if aviso:
        _avisar(db, settings, request, usuario, uid, aviso)
    return JSONResponse({"ok": True, "relacion": rel})


def _avisar(db: Session, settings, request: Request, usuario: Usuario, uid: int, aviso: str) -> None:
    """The push for a new request (to them) or an acceptance (to whoever asked). Never raises."""
    otro = db.get(Usuario, uid)
    if otro is None:
        return
    mandar = request.app.state.mandar_push
    if aviso == "pidio":
        avisos.amigo_pidio(db, settings, otro, usuario, mandar)
    else:
        avisos.amigo_acepto(db, settings, otro, usuario, mandar)


def _ruta(accion: str):
    def vista(uid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db),
              settings=Depends(get_settings)):
        return _accion(accion, uid, request, usuario, db, settings)
    vista.__name__ = f"api_{accion}"
    router.post(f"/api/amigos/{{uid}}/{accion}")(vista)


for _a in ("pedir", "cancelar", "aceptar", "rechazar", "quitar"):
    _ruta(_a)
