"""The first-start welcome (`/empezar`): a carousel shown once to brand-new accounts (docs/PLAN_BIENVENIDA.md).

`usuarios.bienvenida_pendiente` is turned on by the real sign-up (web/registro_nuevo.py) and off by the POST here; `sitio.inicio`
sends the person to this page while it is on. Three slides and nothing else; `?otra=1` shows them again and changes nothing."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from . import invita_contexto, oauth
from .deps import actual, formulario, get_db, render

router = APIRouter()


def invitacion(db, request: Request) -> dict | None:
    """The group invitation the person arrived through, still valid and with room: the last button joins it."""
    found = invita_contexto.de_cookie(db, request.cookies.get(oauth.COOKIE_VOLVER, ""))
    return None if found is None or found["lleno"] else found


@router.get("/empezar")
def pantalla(request: Request, otra: str = "", usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    again = otra == "1"
    if not again and not usuario.bienvenida_pendiente:
        return RedirectResponse("/", 303)
    return render(request, "empezar.html", otra=again, invitacion=None if again else invitacion(db, request), invita=None)


@router.post("/empezar")
def terminar(form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    usuario.bienvenida_pendiente = False
    db.commit()
    return RedirectResponse("/", 303)   # Inicio hands a pending group invitation back and joins
