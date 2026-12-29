"""G1: perfil de la persona (nombre, apellido, foto opcional).

La foto se recodifica con Pillow (256x256, recorte al centro, WebP): eso borra el EXIF/GPS. Se guarda en la base y solo
la sirve la ruta autenticada `/perfil/foto/{id}` (la dueña, su coach y quienes comparten grupo).
"""
import hashlib
import io

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, lecturas, oauth, onboarding, permisos, photo_limits, usuario_nombre, usuario_web
from .clean_text import one_line
from .deps import actual, formulario, get_db, render
from .moderation import text_filter
from .modelos import Ajustes, Consentimiento, FotoPerfil, ahora
from .privacidad import VERSION_AVISO

MAX_BYTES = 5 * 1024 * 1024
LADO = 256
FORMATOS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELES = 50_000_000
COLORES = 6   # clases av-0..av-5 (tokens del sistema de diseño)
Image.MAX_IMAGE_PIXELS = MAX_PIXELES


class FotoInvalida(ValueError):
    """`args[0]` es la clave i18n del error."""


def iniciales(u) -> str:
    """Dos letras: nombre + apellido. Sin nombre, la inicial del @usuario (nunca del correo)."""
    n, a = (u.nombre or "").strip(), (u.apellido or "").strip()
    if n or a:
        return ((n[:1]) + (a[:1])).upper()
    return (u.usuario or "?")[:1].upper()


def tiene_foto(db: Session, usuario_id: int) -> bool:
    return db.get(FotoPerfil, usuario_id) is not None


def huella_de(datos: bytes) -> str:
    """Short hash of the image bytes: the `?v=` of its address."""
    return hashlib.sha256(datos).hexdigest()[:12]


def con_foto(db: Session, ids) -> dict[int, str]:
    """{id: hash of the photo} of those in `ids` who have one: one query, no image bytes (a row without hash, from before the
    column, is hashed on the fly and the one query that reads its bytes is the only extra)."""
    ids = sorted(set(ids))
    if not ids:
        return {}
    return dict(lecturas.recordar(db, ("con_foto", tuple(ids)), lambda: _leer_con_foto(db, ids)))


def _leer_con_foto(db: Session, ids: list) -> dict[int, str]:
    filas = db.execute(select(FotoPerfil.usuario_id, FotoPerfil.huella).where(FotoPerfil.usuario_id.in_(ids))).all()
    huellas = {u: h for u, h in filas if h}
    faltan = [u for u, h in filas if not h]
    if faltan:
        for u, contenido in db.execute(select(FotoPerfil.usuario_id, FotoPerfil.contenido).where(FotoPerfil.usuario_id.in_(faltan))):
            huellas[u] = huella_de(contenido)
    return huellas


def url_foto(usuario_id: int, huella: str) -> str:
    return f"/perfil/foto/{usuario_id}?v={huella}"


def urls_foto(db: Session, ids) -> dict[int, str]:
    """{id: dirección de su foto, con la huella} de quienes tienen (una consulta). Quien llama decide a quién se le puede mandar."""
    return {i: url_foto(i, h) for i, h in con_foto(db, ids).items()}


def procesar_foto(datos: bytes) -> bytes:
    """Valida y recodifica. Lanza FotoInvalida('perfil.err_...')."""
    if len(datos) > MAX_BYTES:
        raise FotoInvalida("perfil.err_grande")
    try:
        with photo_limits.DECODING, Image.open(io.BytesIO(datos)) as im:
            if im.format not in FORMATOS:
                raise FotoInvalida("perfil.err_formato")
            im.draft("RGB", (LADO * 2, LADO * 2))   # a JPEG decodes already reduced; other formats ignore it
            # Pillow only warns between 1x and 2x MAX_IMAGE_PIXELS, and a few KB can declare that canvas.
            if photo_limits.too_big(im):
                raise FotoInvalida("perfil.err_grande")
            im = ImageOps.exif_transpose(im)
            im = ImageOps.fit(im.convert("RGB"), (LADO, LADO), Image.Resampling.LANCZOS)
    except FotoInvalida:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        raise FotoInvalida("perfil.err_formato")
    salida = io.BytesIO()
    im.save(salida, "WEBP", quality=80, method=6)   # sin pasar exif=: no se guarda ningún metadato
    return salida.getvalue()


def guardar_foto(db: Session, usuario_id: int, datos: bytes) -> None:
    f = db.get(FotoPerfil, usuario_id)
    if f is None:
        db.add(FotoPerfil(usuario_id=usuario_id, contenido=datos, tipo="image/webp", actualizada=ahora(), huella=huella_de(datos)))
    else:
        f.contenido, f.tipo, f.actualizada, f.huella = datos, "image/webp", ahora(), huella_de(datos)


def quitar_foto(db: Session, usuario_id: int) -> None:
    f = db.get(FotoPerfil, usuario_id)
    if f is not None:
        db.delete(f)

router = APIRouter()


def pantalla(request, usuario, db, status=200, error=None, valores=None):
    prueba = auth.es_correo_prueba(usuario.correo)
    if valores is None:
        valores = {"nombre": usuario.nombre or "", "apellido": usuario.apellido or "", "usuario": usuario.usuario or ""}
        if not usuario.nombre and usuario_nombre.es_de_correo(usuario.usuario, usuario.correo):
            valores["usuario"] = ""   # a handle guessed from the email is not shown as if the person had typed it: empty, with a labelled suggestion
        if prueba and not usuario.nombre:   # llega lleno: así el navegador no mete el nombre de quien la está probando
            valores = {"nombre": usuario.correo.partition("@")[0].capitalize(), "apellido": request.state.t("perfil.apellido_prueba")}
    return render(request, "perfil.html", status=status, atleta=usuario, pref="", error=error, v=valores, prueba=prueba,
                  con_apple=bool(usuario.apple_sub),
                  foto=con_foto(db, [usuario.id]).get(usuario.id) or False, primera_vez=not onboarding.completo(db, usuario),
                  falta_aviso=not onboarding.tiene_aviso(db, usuario), version=VERSION_AVISO)


@router.get("/perfil")
def perfil_get(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if onboarding.renueva_aviso(db, usuario):
        return RedirectResponse("/", 303)   # el aviso nuevo se acepta en el diálogo de Hoy
    return pantalla(request, usuario, db)


@router.post("/perfil")
def perfil_post(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    con_apple = bool(usuario.apple_sub)   # Sign in with Apple: we never require a name (guideline 4)
    if con_apple and not onboarding.completo(db, usuario):
        return _accept_notice_only(request, form, usuario, db)
    nombre, apellido = one_line(form.get("nombre")), one_line(form.get("apellido"))
    pedido = usuario_nombre.normalizar(str(form.get("usuario", "")))
    provisional = not usuario.nombre and usuario_nombre.es_de_correo(usuario.usuario, usuario.correo)
    # A handle guessed from the email is never handed back as if the person had typed it.
    valores = {"nombre": nombre, "apellido": apellido, "usuario": pedido or ("" if provisional else usuario.usuario or "")}
    t = request.state.t
    if any(text_filter.blocked(value) for value in (nombre, apellido, f"{nombre} {apellido}", pedido)):
        return pantalla(request, usuario, db, 400, t("mod.err.filtro_guardar"), valores)
    if not con_apple and (not nombre or not apellido):
        return pantalla(request, usuario, db, 400, t("perfil.err_nombre"), valores)
    falta_aviso = not onboarding.tiene_aviso(db, usuario)
    if falta_aviso and form.get("acepto") != "on":
        return pantalla(request, usuario, db, 400, t("perfil.err_aviso"), valores)
    archivo = form.get("foto")
    nueva = None
    if archivo is not None and getattr(archivo, "filename", ""):
        crudo = archivo.file.read(MAX_BYTES + 1)
        if crudo:
            try:
                nueva = procesar_foto(crudo)
            except FotoInvalida as e:
                return pantalla(request, usuario, db, 400, t(e.args[0]), valores)
    if pedido and pedido != usuario.usuario:
        e = usuario_web.estado(db, usuario, pedido)
        if e != "ok":
            return pantalla(request, usuario, db, 400, t("perfil.err_usuario_" + e), valores)
    era_primera = not onboarding.completo(db, usuario)
    sin_nombre = not usuario.nombre
    usuario.nombre, usuario.apellido = nombre or None, apellido or None
    if pedido and pedido != usuario.usuario:
        usuario.usuario = pedido
        try:
            db.flush()   # the unique index decides a race lost between the live check and this save
        except IntegrityError:
            db.rollback()
            return pantalla(request, usuario, db, 400, t("perfil.err_usuario_tomado"), valores)
    elif not pedido and sin_nombre and nombre and usuario_nombre.es_de_correo(usuario.usuario, usuario.correo):
        usuario_nombre.asignar(db, usuario, nombre, apellido)   # first time with a name: the email-based handle becomes pedro.gongora
    if falta_aviso:
        _record_notice(db, usuario)
    if nueva is not None:
        guardar_foto(db, usuario.id, nueva)
    elif form.get("quitar_foto") == "on":
        quitar_foto(db, usuario.id)
    try:
        db.commit()
    except IntegrityError:   # somebody took the handle between the check and the save
        db.rollback()
        return pantalla(request, usuario, db, 400, t("perfil.err_usuario_tomado"), valores)
    if era_primera:
        return _after_first_time(request)
    return RedirectResponse("/perfil?ok=1", 303)


def _record_notice(db, usuario) -> None:
    db.add(Consentimiento(usuario_id=usuario.id, version_aviso=VERSION_AVISO))
    if db.get(Ajustes, usuario.id) is None:
        usuario.sin_plan = True   # todos empiezan sin plan; lo arman desde la app


def _after_first_time(request) -> RedirectResponse:
    """The heart-rate question is not asked here: it comes later, once, in Entreno (`avisos.pedir_pulso`)."""
    if oauth.liga_guardada(request.cookies.get(oauth.COOKIE_VOLVER, "")):
        return RedirectResponse("/", 303)   # arrived through a group invitation or a profile link: no install prompt now, Inicio hands the invitation back
    return RedirectResponse("/instalar?siguiente=/", 303)


def _accept_notice_only(request, form, usuario, db):
    """First /perfil of a Sign in with Apple account: just the privacy notice, no name, handle or photo."""
    if form.get("acepto") != "on":
        return pantalla(request, usuario, db, 400, request.state.t("perfil.err_aviso"))
    if not usuario.nombre and usuario_nombre.es_de_correo(usuario.usuario, usuario.correo):   # an older account: drop the e-mail handle
        usuario_nombre.asignar(db, usuario, usar_correo=False)
    _record_notice(db, usuario)
    db.commit()
    return _after_first_time(request)


@router.post("/privacidad/aceptar")
def aceptar_aviso(form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """El diálogo del aviso nuevo (sobre Hoy). Sin la casilla no se guarda nada y el diálogo vuelve a salir."""
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    if form.get("acepto") == "on" and onboarding.renueva_aviso(db, usuario):
        db.add(Consentimiento(usuario_id=usuario.id, version_aviso=VERSION_AVISO))
        db.commit()
    return RedirectResponse("/", 303)


@router.get("/perfil/foto/{usuario_id}")
def foto(usuario_id: int, v: str = "", usuario=Depends(actual), db: Session = Depends(get_db)):
    # La dueña, su coach, y quienes la ven en lo social (un grupo en común o una amistad aceptada).
    if not (permisos.puede_ver(db, usuario, usuario_id) or permisos.puede_ver_social(db, usuario, usuario_id)):
        return Response(status_code=404)
    f = db.get(FotoPerfil, usuario_id)
    if f is None:
        return Response(status_code=404)
    # With the current hash the bytes can never change under that address: the browser keeps them for a year (it still asks the
    # server for nothing, but every request that does arrive is permission-checked above). Without it, or with an old one: as always.
    if v and v == (f.huella or huella_de(f.contenido)):
        return Response(f.contenido, media_type=f.tipo, headers={"Cache-Control": "private, max-age=31536000, immutable"})
    return Response(f.contenido, media_type=f.tipo, headers={"Cache-Control": "private, no-store"})
