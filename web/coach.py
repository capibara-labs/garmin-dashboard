"""/coach: el atleta da y quita acceso a su coach. Quitar corta de inmediato (puede_ver se revisa en cada petición)."""
import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from . import auth, calculo, grupos
from .deps import actual, formulario, get_db, render
from .modelos import Coach, Usuario
from .moderation.hidden import blocked_with

log = logging.getLogger("web.coach")

router = APIRouter()
INTENTOS_POR_DIA = 10   # emails one person can try: the list tells whether there is an account behind


def coaches_de(db, usuario):
    filas = db.execute(select(Coach, Usuario).join(Usuario, Usuario.id == Coach.coach_id)
                       .where(Coach.atleta_id == usuario.id, Usuario.borrado.is_(None)).order_by(Coach.creado)).all()
    return [{"id": c.id, "nombre": u.apodo or (grupos.nombre_de(u) if u.apple_sub else tapado(u.correo))} for c, u in filas]


def tapado(correo: str) -> str:
    """«p•••@gmail.com»: enough to recognize the coach you typed, without telling the main email of an account found by an extra one."""
    quien, _, sitio = correo.partition("@")
    return f"{quien[:1]}•••@{sitio}"


def atletas_de(db, usuario):
    filas = db.execute(select(Coach, Usuario).join(Usuario, Usuario.id == Coach.atleta_id)
                       .where(Coach.coach_id == usuario.id, Usuario.borrado.is_(None)).order_by(Coach.creado)).all()
    out = []
    for _, a in filas:
        fila = {"id": a.id, "nombre": a.apodo or (grupos.nombre_de(a) if a.apple_sub else a.correo), "datos_al": None, "semana": None}
        try:
            d = calculo.calcular(db, a)
            fila.update(datos_al=(d.get("datos_al") or "")[:10] or None, semana=(d.get("plan") or {}).get("semana_actual"))
        except Exception as e:   # sin ajustes todavía o datos inválidos: se lista igual, sin cifras
            log.warning("coach: cifras de un atleta (%s)", type(e).__name__)
        out.append(fila)
    return out


def pagina(request, usuario, db, status=200, error=None):
    return render(request, "coach.html", status=status, atleta=usuario, pref="", coaches=coaches_de(db, usuario), atletas=atletas_de(db, usuario),
                  ok=request.query_params.get("ok"), error=error)


@router.get("/coach")

def coach_ver(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    return pagina(request, usuario, db)


@router.post("/coach/dar")
def coach_dar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    correo = str(form.get("correo", ""))
    if not auth.correo_valido(correo):
        return pagina(request, usuario, db, status=400, error=request.state.t("err.correo"))
    limite = request.app.state.__dict__.setdefault("limite_coach", auth.LimitePorIp(tope=INTENTOS_POR_DIA, ventana=86400))
    if not limite.permite(str(usuario.id)):
        return pagina(request, usuario, db, status=429, error=request.state.t("entrar.muchos_intentos"))
    otro = auth.buscar_por_correo(db, correo)
    if otro is not None and otro.id != usuario.id and otro.id not in blocked_with(db, usuario.id) and db.scalar(
            select(Coach.id).where(Coach.atleta_id == usuario.id, Coach.coach_id == otro.id)) is None:
        db.add(Coach(atleta_id=usuario.id, coach_id=otro.id))
        db.commit()
    return RedirectResponse("/coach?ok=1", 303)   # mismo mensaje exista o no la cuenta (o seas tú, o alguno bloqueó al otro)


@router.post("/coach/quitar/{coach_id}")
def coach_quitar(request: Request, coach_id: int, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    fila = db.get(Coach, coach_id)
    if fila is not None and fila.atleta_id == usuario.id:
        db.delete(fila)
        db.commit()
    return RedirectResponse("/coach?ok=quitado", 303)
