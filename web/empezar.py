"""The first-start welcome (`/empezar`): a carousel shown once to brand-new accounts (docs/PLAN_BIENVENIDA.md).

`usuarios.bienvenida_pendiente` is turned on by the real sign-up (web/registro_nuevo.py) and off by the POST here; `sitio.inicio`
sends the person to this page while it is on. `?otra=1` shows it again without the closing question and changes nothing."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from . import invita_contexto, oauth
from .deps import actual, formulario, get_db, render

router = APIRouter()

# The only places the answer to «¿Qué quieres hacer primero?» can lead: never an address taken from the request.
DESTINATIONS = {"amigos": "/grupos/nuevo", "solo": "/#viaje/mio"}


def cierre(db, request: Request) -> dict:
    """The last screen: the invitation the person arrived through (still valid and with room), or the question."""
    invitation = invita_contexto.de_cookie(db, request.cookies.get(oauth.COOKIE_VOLVER, ""))
    if invitation is None or invitation["lleno"]:
        return {"tipo": "pregunta"}
    return {"tipo": "invita", "quien": invitation["quien"], "grupo": invitation["grupo"]}


@router.get("/empezar")
def pantalla(request: Request, otra: str = "", usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    again = otra == "1"
    if not again and not usuario.bienvenida_pendiente:
        return RedirectResponse("/", 303)
    return render(request, "empezar.html", otra=again, cierre=None if again else cierre(db, request), invita=None)


@router.post("/empezar")
def terminar(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    usuario.bienvenida_pendiente = False
    db.commit()
    if oauth.LIGA_GRUPO.fullmatch(request.cookies.get(oauth.COOKIE_VOLVER, "")):
        return RedirectResponse("/", 303)   # Inicio hands the group invitation back and joins
    return RedirectResponse(DESTINATIONS.get(str(form.get("quiero", "")), "/"), 303)
