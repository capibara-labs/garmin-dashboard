"""The single «Ajustes» screen (`/ajustes/inicio`): one list of rows grouped Tú · Avisos · Entrenamiento · Avanzado instead of ten pills above every
settings page. Python decides which rows exist (a walker never sees zones, plan, coach, InBody or «Conectar IA»; their URLs keep working)."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from . import app_nativa, hora, primer_inicio, watch_warnings
from .atleta import crudo_de
from .deps import actual, get_db, render

router = APIRouter()


def grupos_de(*, entreno: bool, con_plan: bool) -> list[dict]:
    """[{id, filas: [{id, url}]}] in screen order. `entreno`: has a plan or trains (not only walks); `con_plan`: the plan row opens the plan page,
    otherwise the new-plan form (never the old GitHub wizard). Pure; the titles come from i18n `ajustes.fila.<id>`."""
    entrenamiento = [("zonas", "/ajustes/zonas"), ("plan", "/plan/acciones" if con_plan else "/plan/nuevo"), ("coach", "/coach"), ("inbody", "/cuerpo")]
    avanzado = [("historial", "/historial"), ("datos", "/privacidad/mis-datos")]
    if entreno:
        avanzado.insert(1, ("ia", "/conexiones"))
    grupos = [("tu", [("perfil", "/perfil"), ("general", "/ajustes"), ("formas", "/cuenta/formas")]),
              ("avisos", [("notificaciones", "/notificaciones")])]
    if entreno:
        grupos.append(("entrenamiento", entrenamiento))
    grupos.append(("avanzado", avanzado))
    return [{"id": g, "filas": [{"id": i, "url": u} for i, u in filas]} for g, filas in grupos]


@router.get("/ajustes/inicio")
def ajustes_inicio(request: Request, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    con_plan = primer_inicio.tiene_plan(db, usuario)
    grupos = grupos_de(entreno=primer_inicio.entreno(db, usuario, con_plan), con_plan=con_plan)
    pista_millas = request.state.idioma == "en" and usuario.unidades is None   # English and never chose: km stay, but the units row is pointed at
    watch_row = app_nativa.es_app(request)   # the watch connects in the phone app only
    watch_dot = watch_row and watch_warnings.something_missing(db, usuario.id, hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario)))
    return render(request, "ajustes_hub.html", grupos=grupos, pista_millas=pista_millas, watch_row=watch_row, watch_dot=watch_dot,
                  version=app_nativa.app_version(request))
