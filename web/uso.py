"""`POST /api/uso`: cuántas veces al día se abre la app (y si es instalada: `app`), a qué pantallas se entra y qué notificaciones se tocan (docs/historial/PLAN_USO.md).

Guarda solo contadores en `uso_diario` (persona, día local, evento, veces): sin hora, IP, navegador ni texto. Lo manda `site/uso.js` con
sendBeacon y `site/sw.js` al tocar una notificación. Solo con sesión, sin CSRF (es un beacon), cuerpo máximo 256 B, tope por persona;
responde 204 siempre y nunca lanza. Las páginas Jinja (Aprende, Ajustes) cuentan su pantalla con `contar_pantalla` desde su ruta.
"""
import json
import re
import threading
import time
from datetime import date, datetime, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .atleta import crudo_de
from . import auth, hora
from .deps import cuerpo
from .modelos import (ActividadManual, ChatMensaje, DatoGarmin, Invitacion, InvitacionPersona, Logro, MiembroGrupo, Noche, NotificacionApagada, NotificacionEnviada, Plan,
                      SuscripcionPush, UsoDiario, Usuario, Viaje)
from .push import TIPOS
from .viaje_km import CORRER

router = APIRouter()
MAX_CUERPO = 256
POR_MINUTO = 60
DIAS_GUARDADO = 90
PANTALLAS = ("hoy", "plan", "progreso", "viaje", "pasaporte", "grupo", "chat", "monito", "aprende", "ajustes")
_TIPOS_PUSH = "|".join(TIPOS + ("prueba",))
_VALIDO = re.compile(rf"abrir|app|p:(?:{'|'.join(PANTALLAS)})|push:(?:{_TIPOS_PUSH})")
_TOPE_PERSONAS = 2000
_candado = threading.Lock()
_ventanas: dict[int, list[float]] = {}   # persona -> instantes (monotónicos) del último minuto
_limpiado: list[date] = []   # el día de la última limpieza de este proceso


def evento_valido(e) -> bool:
    return isinstance(e, str) and _VALIDO.fullmatch(e) is not None


def dentro_del_tope(llave: int, reloj=time.monotonic) -> bool:
    """Cuenta este envío; False si la persona ya mandó `POR_MINUTO` en el último minuto."""
    ahora = reloj()
    with _candado:
        if len(_ventanas) >= _TOPE_PERSONAS and llave not in _ventanas:
            for k in [k for k, v in _ventanas.items() if not v or v[-1] < ahora - 60]:
                del _ventanas[k]
            if len(_ventanas) >= _TOPE_PERSONAS:
                _ventanas.clear()
        v = [t for t in _ventanas.get(llave, ()) if t > ahora - 60]
        if len(v) >= POR_MINUTO:
            _ventanas[llave] = v
            return False
        v.append(ahora)
        _ventanas[llave] = v
        return True


def sumar(db: Session, usuario_id: int, dia: date, evento: str) -> bool:
    """Suma una vez al evento del día (UPDATE ... + 1; si no hay fila, INSERT, y si otro hilo la creó a la vez, UPDATE otra vez). No hace commit.
    Un evento fuera de la lista blanca se ignora (False). Una vez al día por proceso borra lo de más de `DIAS_GUARDADO` días."""
    if not evento_valido(evento):
        return False
    donde = (UsoDiario.usuario_id == usuario_id, UsoDiario.dia == dia, UsoDiario.evento == evento)
    suma = sa.update(UsoDiario).where(*donde).values(veces=UsoDiario.veces + 1)
    if not db.execute(suma).rowcount:
        try:
            with db.begin_nested():
                db.add(UsoDiario(usuario_id=usuario_id, dia=dia, evento=evento, veces=1))
        except IntegrityError:
            db.execute(suma)
    if not _limpiado or _limpiado[0] != dia:
        _limpiado[:] = [dia]
        db.execute(sa.delete(UsoDiario).where(UsoDiario.dia < dia - timedelta(days=DIAS_GUARDADO)))
    return True


def contar_pantalla(request: Request, db: Session, usuario, pantalla: str) -> None:
    """Para las páginas Jinja: cuenta que `usuario` entró a `pantalla`. Si truena, la página sigue igual."""
    try:
        with db.begin_nested():
            sumar(db, usuario.id, hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario)), f"p:{pantalla}")
        db.commit()
    except Exception:   # noqa: BLE001  contar nunca tumba una página
        pass


@router.post("/api/uso", status_code=204)
def uso(request: Request):
    try:
        sesion = request.cookies.get(auth.COOKIE_SESION)
        if not sesion:
            return Response(status_code=204)
        largo = request.headers.get("content-length")
        if largo is not None and largo.isdigit() and int(largo) > MAX_CUERPO:
            return Response(status_code=204)
        crudo = cuerpo(request)
        if len(crudo) > MAX_CUERPO:
            return Response(status_code=204)
        c = json.loads(crudo)
        evento = c.get("e") if isinstance(c, dict) else None
        if not evento_valido(evento):
            return Response(status_code=204)
        db = request.app.state.sesiones()
        try:
            u = auth.usuario_de_sesion(db, sesion)
            if u is not None and dentro_del_tope(u.id):
                sumar(db, u.id, hora.hoy_de(request.app.state.reloj, crudo_de(db, u)), evento)
                db.commit()
        finally:
            db.close()
    except Exception:   # noqa: BLE001  contar nunca tumba nada
        pass
    return Response(status_code=204)


# --- U2: el uso que muestra /admin/panel (web/admin_panel.py) ---

DIAS_VISTA = (7, 30, 90)
CLAVES_ENVIADAS = {"invitacion_grupo": "invitacion:", "amigos": "amigo:", "chat": "chat:", "coach": "coach:", "postal": "postal:", "corrida": "corrida:", "semana": "semana:", "domingo": "domingo:"}   # `grupo`: dos prefijos; `social`: las respuestas a comentarios no guardan clave


def dias_de(valor) -> int:
    """`?dias=`: solo 7, 30 o 90; cualquier otra cosa, 30."""
    return int(valor) if isinstance(valor, str) and valor in ("7", "30", "90") else 30


def _pct(n, total) -> int:
    return round(100 * n / total) if total else 0


def _rango_garmin(db, desde: date):
    """{usuario_id: (corridas en total, corridas desde `desde`)} de Garmin: una sola consulta."""
    c = DatoGarmin.contenido
    inicio = c["startTimeLocal"].as_string()
    nuevas = sa.func.sum(sa.case((inicio >= desde.isoformat(), 1), else_=0))
    filas = db.execute(sa.select(DatoGarmin.usuario_id, sa.func.count(), nuevas).where(
        DatoGarmin.tipo == "actividad", c[("activityType", "typeKey")].as_string().in_(CORRER)).group_by(DatoGarmin.usuario_id)).all()
    return {u: (n, int(v or 0)) for u, n, v in filas}


def aperturas(db: Session, hoy: date, ids: set[int]) -> dict[int, dict[date, int]]:
    """{persona: {día: aperturas}} de los días que se guardan. Una consulta."""
    abrir: dict[int, dict[date, int]] = {}
    for uid, dia, n in db.execute(sa.select(UsoDiario.usuario_id, UsoDiario.dia, sa.func.sum(UsoDiario.veces)).where(
            UsoDiario.evento == "abrir", UsoDiario.dia >= hoy - timedelta(days=DIAS_GUARDADO - 1), UsoDiario.dia <= hoy).group_by(UsoDiario.usuario_id, UsoDiario.dia)):
        if uid in ids:
            abrir.setdefault(uid, {})[dia] = int(n)
    return abrir


def eventos(db: Session, desde: date, ids: set[int]) -> dict[int, dict[str, int]]:
    """{persona: {evento: veces}} desde ese día. Una consulta."""
    out: dict[int, dict[str, int]] = {}
    for uid, ev, n in db.execute(sa.select(UsoDiario.usuario_id, UsoDiario.evento, sa.func.sum(UsoDiario.veces)).where(
            UsoDiario.dia >= desde).group_by(UsoDiario.usuario_id, UsoDiario.evento)):
        if uid in ids:
            out.setdefault(uid, {})[ev] = int(n)
    return out


def por_persona(db: Session, hoy: date, dias: int, ids: set[int], abrir: dict, por_evento: dict) -> dict[int, dict]:
    """Lo que cada persona usó en la ventana (0 en todo si no entró)."""
    desde = hoy - timedelta(days=dias - 1)
    chat = {u: int(n) for u, n in db.execute(sa.select(ChatMensaje.autor_id, sa.func.count()).where(
        ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False), ChatMensaje.creado >= datetime.combine(desde, datetime.min.time())).group_by(ChatMensaje.autor_id))}
    semanas = {u: int(n) for u, n in db.execute(sa.select(Logro.usuario_id, sa.func.count()).where(
        Logro.tipo == "semana", Logro.fecha >= desde).group_by(Logro.usuario_id))}
    out = {}
    for uid in ids:
        ev = por_evento.get(uid, {})
        dias_activos = sum(1 for d in abrir.get(uid, {}) if d >= desde)
        out[uid] = {"dias_activos": dias_activos, "por_dia": round(ev.get("abrir", 0) / dias_activos, 1) if dias_activos else None,
                    "pantallas": sorted(((e[2:], n) for e, n in ev.items() if e.startswith("p:") and e[2:] in PANTALLAS), key=lambda x: (-x[1], x[0])),
                    "tocadas": sum(n for e, n in ev.items() if e.startswith("push:")), "chat": chat.get(uid, 0), "semanas": semanas.get(uid, 0)}
    return out


def resumen(db: Session, hoy: date, dias: int, personas: dict[int, Usuario], abrir: dict[int, dict[date, int]]) -> dict:
    """La parte de uso de `/admin/panel`, con consultas agregadas (GROUP BY), no una por persona. `personas`: las cuentas que cuentan; `abrir`: `aperturas`.
    `hoy` es la fecha local del admin; `dias` ya viene validado (`dias_de`). Lo que de verdad no se sabe sale como None («—»)."""
    desde = hoy - timedelta(days=dias - 1)
    desde_dt = datetime.combine(desde, datetime.min.time())
    ids = set(personas)

    def activas(primero: int, ultimo: int = 0) -> set[int]:
        """Quiénes entraron entre hace `primero` días y hace `ultimo`."""
        a, b = hoy - timedelta(days=primero), hoy - timedelta(days=ultimo)
        return {u for u, v in abrir.items() if any(a <= d <= b for d in v)}
    act7, act_ventana = activas(6), activas(dias - 1)
    aper7 = sum(n for v in abrir.values() for d, n in v.items() if d >= hoy - timedelta(days=6))
    cifras = {"hoy": len(activas(0)), "d7": len(act7), "d7_antes": len(activas(13, 7)), "d30": len(activas(29)), "cuentas": len(ids),
              "aperturas_hoy": sum(v.get(hoy, 0) for v in abrir.values()), "promedio7": round(aper7 / len(act7), 1) if act7 else None}

    # barras por día, de la más vieja a hoy
    barras = []
    for k in reversed(range(dias)):
        d = hoy - timedelta(days=k)
        barras.append({"dia": d.isoformat(), "personas": sum(1 for v in abrir.values() if d in v), "aperturas": sum(v.get(d, 0) for v in abrir.values())})
    tope = max(b["personas"] for b in barras)
    for b in barras:
        b["pct"] = _pct(b["personas"], tope)

    por_evento = eventos(db, desde, ids)
    pantallas: dict[str, list[int]] = {}
    tocadas = {t: 0 for t in push_tipos()}
    for v in por_evento.values():
        for ev, n in v.items():
            if ev[2:] in PANTALLAS and ev.startswith("p:"):
                p = pantallas.setdefault(ev[2:], [0, 0])
                p[0], p[1] = p[0] + 1, p[1] + n
            elif ev[5:] in tocadas and ev.startswith("push:"):
                tocadas[ev[5:]] += n
    topep = max((v[1] for v in pantallas.values()), default=0)
    pantallas_ = [{"pantalla": p, "personas": n, "veces": veces, "pct": _pct(veces, topep)} for p, (n, veces) in sorted(pantallas.items(), key=lambda x: (-x[1][1], x[0]))]

    # notificaciones: enviadas (el tipo se deduce del prefijo de la clave) y tocadas
    caso = sa.case(*[(NotificacionEnviada.clave.like(pre + "%"), tipo) for tipo, pre in CLAVES_ENVIADAS.items()],
                   (NotificacionEnviada.clave.like("grupo:%") | NotificacionEnviada.clave.like("grupoact:%"), "grupo"), else_="otro")
    enviadas = {t: int(n) for t, n in db.execute(sa.select(caso, sa.func.count()).where(NotificacionEnviada.fecha >= desde_dt).group_by(caso))}
    notificaciones = [{"tipo": t, "enviadas": None if t in ("social", "prueba") else enviadas.get(t, 0), "tocadas": n} for t, n in tocadas.items()]
    notificaciones.sort(key=lambda n: (-(n["enviadas"] or 0), -n["tocadas"], n["tipo"]))

    # group invitations by search: sent and accepted in the window
    invitadas = [db.scalar(sa.select(sa.func.count()).select_from(InvitacionPersona).where(InvitacionPersona.de_id.in_(ids), *donde)) or 0 for donde in (
        (InvitacionPersona.creada >= desde_dt,), (InvitacionPersona.respondida >= desde_dt, InvitacionPersona.estado == "aceptada"))]
    creadas, usadas = db.execute(sa.select(sa.func.count(), sa.func.count(Invitacion.usada_en)).select_from(Invitacion)).one()

    # corridas: Garmin (la copia de GitHub), el celular, el GPS de la app y a mano; las duplicadas están ocultas
    garmin = {u: v for u, v in _rango_garmin(db, desde).items() if u in ids}
    corridas = {"garmin": sum(v[1] for v in garmin.values()), "celular": 0, "app": 0, "mano": 0}
    corrieron = {u for u, v in garmin.items() if v[0]}
    for uid, origen, n in db.execute(sa.select(ActividadManual.usuario_id, ActividadManual.origen, sa.func.sum(sa.case((ActividadManual.fecha >= desde, 1), else_=0))).where(
            ActividadManual.tipo == "correr", ActividadManual.oculta.is_(False)).group_by(ActividadManual.usuario_id, ActividadManual.origen)):
        if uid in ids:
            corrieron.add(uid)
            corridas[origen if origen in corridas else "celular"] += int(n or 0)
    semanas_v = dias / 7

    # embudo de arranque (todas las cuentas)
    con_datos = set(garmin) | {i for i, u in personas.items() if u.gh_instalacion and u.repo}
    for columna in (ActividadManual.usuario_id, Noche.usuario_id):
        con_datos |= {u for (u,) in db.execute(sa.select(columna).distinct())}
    con_plan = {u for (u,) in db.execute(sa.select(Plan.usuario_id))}
    embudo = [{"paso": p, "n": len(quienes & ids), "de": len(ids), "pct": _pct(len(quienes & ids), len(ids))} for p, quienes in (
        ("cuenta", ids), ("datos", con_datos), ("plan", con_plan), ("corrida", corrieron), ("entro", act7))]

    personas_uso = por_persona(db, hoy, dias, ids, abrir, por_evento)
    en_viaje = {u for (u,) in db.execute(sa.select(Viaje.usuario_id).where(Viaje.usuario_id.is_not(None), Viaje.ruta.is_not(None)))} & ids
    en_viaje_grupo = {u for (u,) in db.execute(sa.select(MiembroGrupo.usuario_id).join(Viaje, Viaje.grupo_id == MiembroGrupo.grupo_id).where(Viaje.ruta.is_not(None)))} & ids
    sirve = {"semanas_completas": sum(p["semanas"] for p in personas_uso.values()), "personas_con_semana": sum(1 for p in personas_uso.values() if p["semanas"]),
             "corridas": {k: round(n / semanas_v, 1) for k, n in corridas.items()}, "viaje": len(en_viaje), "viaje_grupo": len(en_viaje_grupo)}

    suscritas = {u for (u,) in db.execute(sa.select(SuscripcionPush.usuario_id).distinct())} & ids
    apagadas: dict[str, int] = {}
    for u, t in db.execute(sa.select(NotificacionApagada.usuario_id, NotificacionApagada.tipo)):
        if u in ids and t in TIPOS:
            apagadas[t] = apagadas.get(t, 0) + 1
    idiomas = [u.idioma for u in personas.values()]
    ajustes = {"suscritas": len(suscritas), "cuenta_apagada": sum(1 for u in personas.values() if u.notificaciones is False), "apagadas": sorted(apagadas.items()),
               "instalada": sum(1 for u in act_ventana if "app" in por_evento.get(u, {})), "abren": len(act_ventana),
               "es": idiomas.count("es"), "en": idiomas.count("en"), "sin_idioma": sum(1 for i in idiomas if i not in ("es", "en"))}
    return {"dias": dias, "cifras": cifras, "barras": barras, "tope": tope, "pantallas": pantallas_, "notificaciones": notificaciones, "sin_entrar": len(ids - act_ventana),
            "invitaciones": {"enviadas": invitadas[0], "aceptadas": invitadas[1], "creadas": creadas, "usadas": usadas},
            "personas": personas_uso, "embudo": embudo, "sirve": sirve, "ajustes": ajustes}


def push_tipos() -> tuple:
    return TIPOS + ("prueba",)
