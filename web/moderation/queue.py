"""/admin/reportes: the admin's queue of open reports, with the reported content and the actions (admin only; 404 for anyone else).

Actions: delete the message/photo/comment, remove the person from a group, suspend (or reactivate) the account, dismiss.
All POSTs carry the CSRF token. Resolving an action closes every open report about the same target (or person)."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.orm import Session

from .. import chat, fotos_chat, grupos, menciones
from ..admin import admin_de, es_admin
from ..deps import actual, formulario, get_db, render, settings as get_settings
from ..modelos import ChatMensaje, Comentario, Grupo, MiembroGrupo, Reporte, Sesion, Usuario, ahora

router = APIRouter()

NOMBRE_GRUPOS_MAX = 5


def about_message(mid: int):
    """Filter: the reports about this chat message, blocks made from it included."""
    return or_(and_(Reporte.tipo.in_(CHAT_TYPES), Reporte.objetivo_id == mid), and_(Reporte.tipo == "bloqueo", Reporte.mensaje_id == mid))


def _persona(db: Session, uid: int | None) -> dict | None:
    u = db.get(Usuario, uid) if uid is not None else None
    if u is None:
        return None
    return {"id": u.id, "nombre": grupos.nombre_de(u), "correo": u.correo, "suspendido": u.suspendido is not None, "borrado": u.borrado is not None}


CHAT_TYPES = ("chat_mensaje", "chat_foto")


def _message_id(r: Reporte) -> int | None:
    """The chat message a report is about: its target, or the one a block was made from."""
    if r.tipo in CHAT_TYPES:
        return r.objetivo_id
    return r.mensaje_id if r.tipo == "bloqueo" else None


def _contenido(db: Session, r: Reporte, idioma: str) -> dict:
    """What the report points at, as text for the admin: {texto, foto (message id), borrado}."""
    if _message_id(r) is not None:
        m = db.get(ChatMensaje, _message_id(r))
        if m is None or m.borrado:
            return {"texto": None, "foto": None, "borrado": True}
        return {"texto": menciones.legible(db, m.grupo_id, m.texto, idioma), "foto": m.id if m.foto_clave else None, "borrado": False}
    if r.tipo == "comentario":
        c = db.get(Comentario, r.objetivo_id)
        return {"texto": c.texto if c else None, "foto": None, "borrado": c is None}
    return {"texto": None, "foto": None, "borrado": False}


def _grupos_de(db: Session, r: Reporte) -> list[dict]:
    """Groups the admin can remove the reported person from: the message's group, or those the reporter and the person share."""
    if r.reportado_id is None:
        return []
    q = select(Grupo).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id).where(MiembroGrupo.usuario_id == r.reportado_id, Grupo.directo.is_(False))
    if r.grupo_id is not None:
        q = q.where(Grupo.id == r.grupo_id)
    else:
        q = q.where(Grupo.id.in_(select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == r.reportante_id)))
    return [{"id": g.id, "nombre": g.nombre} for g in db.scalars(q.order_by(Grupo.nombre).limit(NOMBRE_GRUPOS_MAX))]


def _es_directo(db: Session, r: Reporte) -> bool:
    """True when the reported message is in a direct conversation (no group name, no member to remove)."""
    return r.grupo_id is not None and bool(db.scalar(select(Grupo.directo).where(Grupo.id == r.grupo_id)))


def filas(db: Session, idioma: str) -> list[dict]:
    out = []
    for r in db.scalars(select(Reporte).where(Reporte.estado == "abierto").order_by(Reporte.id)):
        out.append({"id": r.id, "tipo": r.tipo, "motivo": r.motivo, "nota": r.nota, "creado": r.creado.strftime("%Y-%m-%d %H:%M"),
                    "reportante": _persona(db, r.reportante_id), "reportado": _persona(db, r.reportado_id),
                    "contenido": _contenido(db, r, idioma), "con_contenido": r.tipo == "comentario" or _message_id(r) is not None, "grupos": _grupos_de(db, r), "directo": _es_directo(db, r)})
    return out


def _cerrar(db: Session, admin_id: int, estado: str, *filtros) -> None:
    for r in db.scalars(select(Reporte).where(Reporte.estado == "abierto", *filtros)):
        r.estado, r.resuelto_por, r.resuelto_en = estado, admin_id, ahora()


def _pagina(request, db, admin, **extra):
    return render(request, "admin_reportes.html", atleta=admin, pref="", reportes=filas(db, request.state.idioma), **extra)


def _reporte(db: Session, rid: int) -> Reporte:
    r = db.get(Reporte, rid)
    if r is None or r.estado != "abierto":
        raise HTTPException(404)
    return r


@router.get("/admin/reportes")
def lista(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return _pagina(request, db, admin_de(usuario, settings))


@router.get("/admin/reportes/{rid}/foto")
def foto(rid: int, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """The reported photo, for the admin only (the admin is not a member of the group)."""
    admin_de(usuario, settings)
    r = db.get(Reporte, rid)
    mid = _message_id(r) if r is not None else None
    m = db.get(ChatMensaje, mid) if mid is not None else None
    clave, gid = (m.foto_clave, m.grupo_id) if m is not None and not m.borrado else (None, None)
    db.commit()   # release the connection before the network
    datos = fotos_chat.leer(settings, gid, clave) if clave else None
    if datos is None:
        raise HTTPException(404)
    return Response(datos, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.post("/admin/reportes/{rid}/borrar")
def borrar(rid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Deletes the reported message/photo/comment (the same code as the author's own delete)."""
    admin = admin_de(usuario, settings)
    r = _reporte(db, rid)
    if r.tipo == "comentario":
        db.execute(delete(Comentario).where(Comentario.id == r.objetivo_id))
        _cerrar(db, admin.id, "atendido", Reporte.tipo == r.tipo, Reporte.objetivo_id == r.objetivo_id)
    else:
        mid = _message_id(r)
        if mid is None:
            raise HTTPException(404)
        m = db.get(ChatMensaje, mid)
        if m is not None and not m.borrado:
            chat.borrar_mensaje(db, m)
        _cerrar(db, admin.id, "atendido", about_message(mid))
    db.commit()
    return RedirectResponse("/admin/reportes", 303)


@router.post("/admin/reportes/{rid}/sacar")
def sacar(rid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Removes the reported person from one group (`grupo_id`, among those offered for that report)."""
    admin = admin_de(usuario, settings)
    r = _reporte(db, rid)
    ident = str(form.get("grupo_id", ""))
    if r.reportado_id is None or not re.fullmatch(r"[0-9]{1,9}", ident) or int(ident) not in {g["id"] for g in _grupos_de(db, r)}:
        raise HTTPException(404)
    grupos._salir(db, int(ident), r.reportado_id)
    grupos.anular_ligas(db, int(ident))
    _cerrar(db, admin.id, "atendido", Reporte.id == r.id)
    db.commit()
    return RedirectResponse("/admin/reportes", 303)


@router.post("/admin/reportes/{rid}/suspender")
def suspender(rid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Suspends the reported account: its sessions are deleted and it can no longer sign in or use the API."""
    admin = admin_de(usuario, settings)
    r = _reporte(db, rid)
    persona = db.get(Usuario, r.reportado_id) if r.reportado_id is not None else None
    if persona is None or persona.borrado is not None or es_admin(persona, settings):
        raise HTTPException(404)
    persona.suspendido = ahora()
    db.execute(delete(Sesion).where(Sesion.usuario_id == persona.id))
    request.app.state.memoria_idioma.olvidar_persona(persona.id)
    _cerrar(db, admin.id, "atendido", Reporte.reportado_id == persona.id)
    db.commit()
    return RedirectResponse("/admin/reportes", 303)


@router.post("/admin/reportes/{rid}/reactivar")
def reactivar(rid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Lifts a suspension (offered next to any report about a suspended person); the report stays open."""
    admin_de(usuario, settings)
    r = _reporte(db, rid)
    persona = db.get(Usuario, r.reportado_id) if r.reportado_id is not None else None
    if persona is None:
        raise HTTPException(404)
    persona.suspendido = None
    db.commit()
    return RedirectResponse("/admin/reportes", 303)


@router.post("/admin/reportes/{rid}/descartar")
def descartar(rid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    r = _reporte(db, rid)
    _cerrar(db, admin.id, "descartado", Reporte.id == r.id)
    db.commit()
    return RedirectResponse("/admin/reportes", 303)
