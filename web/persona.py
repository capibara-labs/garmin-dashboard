"""Social S5: el perfil de una persona (`GET /api/juntos/persona/<id>`; también `/@usuario` exacto) y sus dos escrituras (`POST /api/perfil`).

Todo sale del data.json ya calculado (y en caché) de esa persona, igual que `feed.py` y `grupos_resumen.py`, y solo una lista blanca:
nombre, foto, frase, nivel, grupos en común, amigos, km de toda la vida, sellos y viaje (`profile_trip.py`, solo lectura), minutos de la semana,
qué le falta del plan, el plan por bloques, minutos por semana, racha, carreras y actividades (las del feed). Nunca nombres de Garmin, GPS, IDs,
fecha de nacimiento, correo, peso/InBody, HRV, sueño ni FC en reposo. Quién la ve lo decide `permisos` (grupo en común o amistad aceptada, y los
interruptores); quien no puede ver recibe, solo en tres casos (se deja encontrar por nombre, hay solicitud entre las dos o llegó con su @usuario
exacto), `{limitada, relacion, id, usuario, nombre, viste}`; todo lo demás, el mismo 404. El perfil propio sale completo, con `interruptores`.
Mirar a alguien nunca escribe nada en la base.
"""
import logging
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard import i18n, semanal

from . import amigos, auth, calculo, clean_text, feed, grupos, invitaciones_persona, km_vida, logros, oauth, permisos, profile_trip, semana_plan, usuario_nombre
from .moderation.hidden import hidden_for
from .moderation import text_filter
from .deps import actual, formulario, get_db, settings as get_settings
from .modelos import Grupo, MiembroGrupo, Plan, Usuario

log = logging.getLogger("web.persona")

MAX_CARRERAS = 3
NIVELES = ("empezando", "base", "corredor")
ACTIVIDADES_PERFIL = 10
FRASE_MAX = 80


def _en_comun(db: Session, viewer: Usuario, dueno: Usuario) -> list[dict]:
    """Grupos que comparten (para sí mismo: todos los suyos), por nombre."""
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == viewer.id)
    suyos = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == dueno.id)
    filas = db.scalars(select(Grupo).where(Grupo.id.in_(mios), Grupo.id.in_(suyos)).order_by(Grupo.nombre)).all()
    return [{"id": g.id, "nombre": g.nombre} for g in filas]


def _en_pausa(db: Session, viewer: Usuario, dueno: Usuario) -> bool:
    """En pausa en todos los grupos que comparten con quien mira (igual que el feed; un amigo nunca): sus datos no salen. Para uno mismo, en todos sus grupos
    (así la vista previa «Así te ven» enseña lo mismo que ve el grupo)."""
    if viewer.id != dueno.id and permisos.son_amigos(db, viewer, dueno.id):
        return False   # a group's pause only silences that group: a friend still sees
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == viewer.id)
    pausas = db.scalars(select(MiembroGrupo.pausado).where(MiembroGrupo.usuario_id == dueno.id, MiembroGrupo.grupo_id.in_(mios))).all()
    return bool(pausas) and all(pausas)


def _nivel(db: Session, uid: int) -> str | None:
    p = db.get(Plan, uid)
    n = ((p.plan or {}).get("meta") or {}).get("nivel") if p else None
    return n if n in NIVELES else None


def _datos(db: Session, dueno: Usuario) -> dict | None:
    try:
        return calculo.calcular_base(db, dueno)
    except Exception:   # sin ajustes, sin datos o data.json inválido: el perfil sale sin esas secciones
        log.info("persona: usuario %s sin data.json", dueno.id, exc_info=True)
        return None


def _semana_progreso(s: dict) -> dict:
    """One bar of the profile chart: run minutes and km; a week with walks and no runs counts the walks (same rule as «Esta semana»)."""
    minutos, km = s.get("minutos") or 0, s.get("km") or 0
    if not minutos and not km:
        minutos, km = s.get("min_todo") or 0, s.get("km_todo") or 0
    return {"inicio": s["inicio"], "actual": bool(s.get("actual")), "minutos": round(minutos), "km": round(km, 1)}


def _usable(owner: Usuario | None) -> bool:
    """A live account: never deleted, merged into another or suspended."""
    return owner is not None and owner.borrado is None and owner.fusionada_en is None and owner.suspendido is None


def _behind_the_wall(viewer: Usuario, owner: Usuario) -> bool:
    """Demo accounts (`.test`) and real ones never see each other."""
    return auth.es_correo_prueba(viewer.correo) != auth.es_correo_prueba(owner.correo)


def _limited(db: Session, viewer: Usuario, owner: Usuario, exact: str | None) -> dict | None:
    """What somebody who may not see the person gets: only who it is, and only when the search would let them find it (`buscable_por_nombre`),
    there is a request between the two, or they came with the exact @username (`exact`, already normalized). Anything else: None (404)."""
    if not invitaciones_persona.invitable(db, viewer, owner):
        return None
    relation = amigos.relacion(db, viewer.id, owner.id)
    asked = relation in (amigos.PIDIO, amigos.ENVIADA)
    if not (owner.buscable_por_nombre or asked or (exact and exact == owner.usuario)):
        return None
    return {"limitada": True, "relacion": relation, "id": owner.id, "usuario": owner.usuario, "nombre": grupos.nombre_de(owner), "viste": []}


def _facts(data: dict | None, ver_plan: bool, ver_act: bool, upcoming: list) -> dict:
    """{racha, mas_larga_km, mas_larga_tipo, carreras, proxima}: the plan switch decides the streak and the next race, the activities switch the rest.
    Same sources as the person's own screens (`racha`, `celebraciones.vigentes`, `carreras`, the plan's events)."""
    facts = {"racha": None, "mas_larga_km": None, "mas_larga_tipo": None, "carreras": None, "proxima": None}
    if not data:
        return facts
    if ver_plan:
        facts["racha"] = (data.get("racha") or {}).get("semanas") or 0
        facts["proxima"] = upcoming[0] if upcoming else None
    if ver_act:
        facts["carreras"] = len(data.get("carreras") or [])
        longest = {x["tipo"]: x for x in (data.get("celebraciones") or {}).get("vigentes") or []}
        best = longest.get("corrida") or longest.get("caminata")
        if best:
            facts["mas_larga_km"], facts["mas_larga_tipo"] = best["km"], best["tipo"]
    return facts


def perfil(db: Session, viewer: Usuario, dueno_id: int, secret: str, request: Request | None = None, exact: str | None = None) -> dict | None:
    """El perfil de `dueno_id` visto por `viewer`; None = 404 (the same for «does not exist» and «not allowed»). `exact`: the @username (normalized)
    the viewer typed or followed, which lets the limited answer through. Reads only: nothing is written on behalf of the person looked at."""
    if dueno_id in hidden_for(db, viewer.id).people:
        return None
    dueno = db.get(Usuario, dueno_id)
    if not _usable(dueno) or _behind_the_wall(viewer, dueno):
        return None
    if not permisos.puede_ver_social(db, viewer, dueno_id):
        return _limited(db, viewer, dueno, exact)
    mia = viewer.id == dueno.id
    pausa = _en_pausa(db, viewer, dueno)
    # What others see: the switches (and a pause). One's own profile comes whole (`show_*`); `comparte` says what the others get, for «Solo tú lo ves».
    ver_plan = False if pausa else bool(dueno.compartir_plan) if mia else permisos.puede_ver_plan(db, viewer, dueno.id)
    ver_act = False if pausa else bool(dueno.compartir_actividades) if mia else permisos.puede_ver_actividades(db, viewer, dueno.id)
    show_plan, show_act = (True, True) if mia else (ver_plan, ver_act)
    out = {"usuario_id": dueno.id, "usuario": dueno.usuario, "nombre": grupos.nombre_de(dueno), "mia": mia, "pausa": pausa,
           "foto": grupos.url_foto(dueno.id, huella) if (huella := grupos.con_foto(db, [dueno.id]).get(dueno.id)) else None,
           "nivel": _nivel(db, dueno.id), "grupos": _en_comun(db, viewer, dueno),
           "comparte": {"plan": ver_plan, "actividades": ver_act},
           "interruptores": {"plan": bool(dueno.compartir_plan), "actividades": bool(dueno.compartir_actividades)},
           "semana": None, "plan": None, "progreso": None, "logros": None, "actividades": None,
           "relacion": amigos.YO if mia else amigos.relacion(db, viewer.id, dueno.id), "frase": dueno.frase or None,
           "amigos_n": len(permisos.amigos_de(db, dueno.id)), "km_total": None, "sellos": None, "sellos_n": 0, "viaje": None, "viajes": [], "viste": [],
           "hechos": _facts(None, False, False, [])}
    data = None if pausa and not mia else _datos(db, dueno)
    if data and (data.get("plan") or {}).get("nivel") in NIVELES:
        out["nivel"] = data["plan"]["nivel"]   # misma fuente que el sitio; sin data.json (pausa) queda el de la base
    upcoming: list = []
    if data:
        hoy = (data.get("generado") or date.today().isoformat())[:10]
        semanas, idx = data.get("semanas_hoy") or [], data.get("semana_hoy_idx") or 0
        actual = semanas[idx] if idx < len(semanas) else None
        libre = data.get("semana_libre")
        if actual and actual.get("plan"):
            out["semana"] = semana_plan.semana_vs_plan(actual, False)
            if show_plan:
                out["semana"] = semana_plan.semana_vs_plan(actual, True)
                out["plan"] = semanal.plan_visible(data.get("plan"), show_act)   # el mismo plan de la pestaña Plan, sin lo privado
        elif libre:
            out["semana"] = {"minutos": round(libre.get("minutos") or 0), "objetivo": None, "faltan": []}
        elif actual and semana_plan.semana_vs_plan(actual, False)["minutos"]:   # «before the plan» (or no plan) but already moving this week
            out["semana"] = semana_plan.semana_vs_plan(actual, False)
        prog = {"semanas": [_semana_progreso(s) for s in (data.get("progreso") or {}).get("semanas") or []],   # el largo lo decide semanal.serie_semanas
                "periodos": [{k: v for k, v in o.items() if k in ("n", "todo", "desde", "hasta")}
                             for o in (data.get("progreso") or {}).get("periodos") or [] if show_plan or not o.get("todo")],   # 4/8/12 y (si comparte el plan) todo el plan
                "racha": None, "carreras": None}
        upcoming = [{"fecha": e["desde"][:10], "distancia_km": e.get("distancia_km")}
                    for e in (data.get("plan") or {}).get("eventos") or [] if e["tipo"] == "carrera" and e["desde"][:10] >= hoy]
        if show_plan:
            prog["racha"] = (data.get("racha") or {}).get("semanas") or 0
            prog["carreras"] = upcoming[:MAX_CARRERAS]
        out["progreso"] = prog
        if show_plan or show_act:   # semanas y planes siguen «compartir plan»; carreras, «compartir actividades»
            out["logros"] = {k: v for k, v in logros.resumen(db, dueno.id, data, show_plan, show_act).items() if v is not None}
    out["hechos"] = _facts(data, show_plan, show_act, upcoming)
    if show_act:
        out["km_total"] = km_vida.total_de(db, dueno.id)
        out["sellos"], out["sellos_n"] = profile_trip.stamps_of(db, request, viewer, dueno) if request is not None else ([], 0)
        out["viajes"] = profile_trip.trips_of(db, request, viewer, dueno) if request is not None else []
        out["viaje"] = out["viajes"][0] if out["viajes"] else None   # the one that moved last (an already open page reads only this one)
        out["viste"] = _worn(db, out["viaje"], dueno)
        f = feed.feed(db, viewer, secret, persona=dueno.id, por_pagina=ACTIVIDADES_PERFIL, datos=data, solo="run")
        otras = any(x["cat"] != "run" for x in feed.actividades_de(db, dueno, secret, False, data))   # para el selector Corridas | Todas
        solo = "run"
        if otras and not f["items"]:   # nothing to show under «Corridas»: open on «Todas» instead of an empty list
            solo = "todas"
            f = feed.feed(db, viewer, secret, persona=dueno.id, por_pagina=ACTIVIDADES_PERFIL, datos=data, solo=None)
        out["actividades"] = {"items": f["items"], "siguiente": f["siguiente"], "hay_otras": otras, "solo": solo}
        out["emojis"] = f["emojis"]
    return out


def _worn(db: Session, trip: dict | None, owner: Usuario) -> list:
    """What the monito of the person wears in the zone of the trip shown (nothing without a trip)."""
    from . import vestuario
    return vestuario.de_persona(db, owner.id, trip["zona_id"]) if trip else []


router = APIRouter()

PERFILES_POR_MINUTO = 30   # the same ceiling as the people search: a @username is a way to look somebody up
ERROR_404 = {"error": "No encontrado."}


def _permite(request: Request, quien: str) -> bool:
    limite = request.app.state.__dict__.setdefault("limite_perfiles", auth.LimitePorIp(tope=PERFILES_POR_MINUTO, ventana=60))
    return limite.permite(quien)


def _answer(db: Session, request: Request, viewer: Usuario, uid: int | None, exact: str | None, secret: str):
    p = perfil(db, viewer, uid, secret, request, exact) if uid is not None else None
    if p is None:
        return JSONResponse(ERROR_404, status_code=404)   # one answer for «does not exist» and «not allowed»
    return {**p, "yo": viewer.id}


@router.get("/api/juntos/persona/@{handle}")
def api_persona_arroba(handle: str, request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """The same profile found by the exact @username (the link `/@usuario` leads here): the limited answer is allowed when it is exact."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    if not _permite(request, f"u{usuario.id}"):
        return JSONResponse({"error": "Demasiadas búsquedas."}, status_code=429)
    nombre = usuario_nombre.normalizar(handle)
    owner = db.scalar(select(Usuario).where(Usuario.usuario == nombre)) if usuario_nombre.valido(nombre) else None
    return _answer(db, request, usuario, owner.id if owner is not None else None, nombre, settings.secret_key)


@router.get("/api/juntos/persona/{uid}")
def api_persona(uid: int, request: Request, usuario: str = "", viewer=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """`?usuario=` carries the exact @username the person was found with: it lets the limited answer through."""
    if viewer is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    if usuario and not _permite(request, f"u{viewer.id}"):
        return JSONResponse({"error": "Demasiadas búsquedas."}, status_code=429)
    return _answer(db, request, viewer, uid, usuario_nombre.normalizar(usuario) or None, settings.secret_key)


@router.get("/@{handle}")
def abrir_perfil(handle: str, request: Request, usuario=Depends(actual)):
    """The link a person shares: with a session, the profile in the site (`/#persona/@usuario`); without one, the usual entry and, after signing
    in or signing up, the profile. The same answer whether the @username exists or not (nothing here reads the database). Never an open redirect:
    only a valid @username is put in the address or in the cookie."""
    quien = f"u{usuario.id}" if usuario is not None else f"ip{auth.ip_de(request)}"
    if not _permite(request, quien):
        return JSONResponse({"error": "Demasiadas búsquedas."}, status_code=429)
    nombre = usuario_nombre.normalizar(handle)
    if not usuario_nombre.valido(nombre) or nombre != handle.lower():
        return RedirectResponse("/", 303)
    liga = f"/@{nombre}"
    if usuario is not None:
        resp = RedirectResponse(f"/#persona/@{nombre}", 303)
        if request.cookies.get(oauth.COOKIE_VOLVER) == liga:
            resp.delete_cookie(oauth.COOKIE_VOLVER, path="/")
        return resp
    resp = RedirectResponse("/entrar", 303)
    resp.set_cookie(oauth.COOKIE_VOLVER, liga, max_age=1800, httponly=True, secure=request.app.state.settings.cookie_segura, samesite="lax", path="/")
    return resp


@router.post("/api/perfil")
def api_perfil(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """The tagline (`frase`, one clean line of at most 80 characters) and the two switches: each field optional, absent = unchanged. Only oneself."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    if "frase" in form:
        if text_filter.blocked(clean_text.one_line(form.get("frase"), FRASE_MAX)):
            return JSONResponse({"error": i18n.t("mod.err.filtro_guardar", request.state.idioma)}, status_code=400)
        usuario.frase = clean_text.one_line(form.get("frase"), FRASE_MAX) or None
    for campo in ("compartir_actividades", "compartir_plan"):
        if campo in form:
            setattr(usuario, campo, str(form.get(campo)).strip().lower() in ("1", "true", "on", "si", "sí"))
    db.commit()
    return {"ok": True, "frase": usuario.frase, "interruptores": {"plan": bool(usuario.compartir_plan), "actividades": bool(usuario.compartir_actividades)}}
