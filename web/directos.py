"""Direct conversations between friends: the list (last message and unread, in a fixed number of queries) and the way to open one.
The messages themselves are the chat of web/chat.py: a conversation is a hidden `grupos` row (`directo=True`, never with members) whose
participants are the two people of an ACCEPTED friendship (`amistades.chat_id`); `chat._entrada` is the single door (docs/PLAN_AMIGOS_PERFIL.md)."""
import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from . import amigos, menciones
from .deps import actual, formulario, get_db
from .moderation.hidden import blocked_with, hidden_for
from .modelos import Amistad, ChatLeido, ChatMensaje, Usuario

router = APIRouter()

TEXTO_ULTIMO = 120   # characters of the last message shown in the list


def _filtro_visible(q, ocultos):
    """What the viewer may see of a message: not reported, not from someone blocked or reported."""
    if ocultos.chat:
        q = q.where(ChatMensaje.id.not_in(ocultos.chat))
    if ocultos.people:
        q = q.where(sa.or_(ChatMensaje.autor_id.is_(None), ChatMensaje.autor_id.not_in(ocultos.people)))
    return q


def sin_leer_directos(db: Session, usuario_id: int, chat_ids: list[int]) -> dict[int, int]:
    """Messages of the other person not yet read, per direct conversation (one query). No read row: everything of theirs is unread."""
    out = {g: 0 for g in chat_ids}
    if not chat_ids:
        return out
    q = (select(ChatMensaje.grupo_id, sa.func.count())
         .outerjoin(ChatLeido, sa.and_(ChatLeido.grupo_id == ChatMensaje.grupo_id, ChatLeido.usuario_id == usuario_id))
         .where(ChatMensaje.grupo_id.in_(chat_ids), ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False),
                sa.or_(ChatMensaje.autor_id.is_(None), ChatMensaje.autor_id != usuario_id),
                ChatMensaje.id > sa.func.coalesce(ChatLeido.ultimo_id, 0))
         .group_by(ChatMensaje.grupo_id))
    for g, n in db.execute(_filtro_visible(q, hidden_for(db, usuario_id))):
        out[g] = n
    return out


def ultimos_directos(db: Session, usuario_id: int, chat_ids: list[int]) -> dict[int, ChatMensaje]:
    """The newest visible message of each conversation (two queries in one: the newest ids, then their rows)."""
    if not chat_ids:
        return {}
    ids = select(sa.func.max(ChatMensaje.id)).where(ChatMensaje.grupo_id.in_(chat_ids), ChatMensaje.tipo == "persona",
                                                    ChatMensaje.borrado.is_(False)).group_by(ChatMensaje.grupo_id)
    ids = _filtro_visible(ids, hidden_for(db, usuario_id))
    return {m.grupo_id: m for m in db.scalars(select(ChatMensaje).where(ChatMensaje.id.in_(ids)))}


def lista_chats(db: Session, yo: Usuario, idioma: str) -> list[dict]:
    """My direct conversations as `[{chat, persona, ultimo, sin_leer}]`: the newest message first, then the friends with nothing written yet
    (alphabetical). `chat` is None until the first use. Friends who are gone, blocked or reported do not come out."""
    ocultos = hidden_for(db, yo.id).people | blocked_with(db, yo.id)
    filas = db.execute(select(Amistad, Usuario).join(Usuario, Usuario.id == sa.case((Amistad.a_id == yo.id, Amistad.b_id), else_=Amistad.a_id))
                       .where(or_(Amistad.a_id == yo.id, Amistad.b_id == yo.id), Amistad.estado == "aceptada", Usuario.borrado.is_(None),
                              Usuario.fusionada_en.is_(None), Usuario.suspendido.is_(None))).all()
    filas = [(f, u) for f, u in filas if u.id not in ocultos]
    chats = [f.chat_id for f, _ in filas if f.chat_id is not None]
    ultimos, pendientes = ultimos_directos(db, yo.id, chats), sin_leer_directos(db, yo.id, chats)
    fotos = amigos._fotos_visibles(db, yo, [u.id for _, u in filas])
    out = []
    for f, u in filas:
        m = ultimos.get(f.chat_id)
        texto = (menciones.armar(m.texto, {}, idioma, yo.id)[0] or "") if m is not None else ""
        ultimo = None if m is None else {"yo": m.autor_id == yo.id, "texto": texto[:TEXTO_ULTIMO], "foto": bool(m.foto_clave),
                                         "creado": m.creado.isoformat()}
        out.append({"chat": f.chat_id, "persona": amigos._persona(u, fotos), "ultimo": ultimo, "sin_leer": pendientes.get(f.chat_id, 0),
                    "_orden": (m.creado.isoformat(), m.id) if m is not None else None})
    con = sorted((x for x in out if x["_orden"] is not None), key=lambda x: x["_orden"], reverse=True)
    sin = sorted((x for x in out if x["_orden"] is None), key=lambda x: x["persona"]["nombre"].lower())
    return [{k: v for k, v in x.items() if k != "_orden"} for x in con + sin]


@router.get("/api/amigos/chats")
def api_chats(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    return lista_chats(db, usuario, request.state.idioma)


@router.post("/api/amigos/{uid}/chat")
def api_abrir(uid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    try:
        chat = amigos.abrir_chat(db, usuario, uid)
        db.commit()
    except amigos.Rechazo as e:
        db.rollback()
        return JSONResponse({"error": e.codigo}, status_code=e.status)
    return {"chat": chat}
