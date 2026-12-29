"""Chat del grupo (docs/historial/PLAN_CHAT.md, F2): mensajes de persona y avisos automáticos, reacciones, sin leer y silencio.
Solo miembros (404 si no); la pausa no impide leer ni escribir. Los automáticos se guardan como `dato` y se escriben al leer,
en el idioma de quien mira; se omiten si su autor hoy está en pausa en ese grupo o no comparte actividades."""
import logging
import re
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from dashboard import premios as premios_motor

from . import amigos, avisos, fotos_chat, grupos, hora, menciones, premios
from .atleta import crudo_de
from .moderation.hidden import Hidden, hidden_for
from .moderation import text_filter
from .db import deshacer
from .deps import actual, formulario, get_db, settings as get_settings
from .feed import EMOJIS
from .modelos import ChatLeido, ChatMensaje, ChatReaccion, Grupo, MiembroGrupo, Reporte, Usuario, ahora

router = APIRouter()
log = logging.getLogger(__name__)

MAX_TEXTO = 500
POR_PAGINA = 50
MAX_POR_MINUTO = 20
MAX_FOTOS_DIA = 30       # fotos por persona en 24 h (cuentan aunque luego las borre)
VISTO_CADA_S = 15        # cada cuánto el sondeo renueva `chat_leido.visto` (sin push a quien lo tuvo abierto hace < 30 s); `fuera=1` lo pone en nulo y la siguiente pregunta lo escribe de inmediato
TIPOS_AUTO = ("corrida", "caminata", "ciudad", "llegada", "semana", "plan", "carrera", "record", "premio", "entro", "salio", "admin", "ruta", "ruta_auto",
              "crece", "fijo", "volvio", "renombro", "salio_cuenta",
              "viaje_empezo", "viaje_cambio", "viaje_volvio", "etapa_cambio")   # «salio_cuenta»: an account was deleted (no author, no name)
_SIN_AUTOR = ("ciudad", "llegada", "ruta_auto")   # avisos del grupo entero: no necesitan nombre
EDITAR_MIN = 15          # minutes after sending during which the author can edit
MAX_ALBUM = 10           # photos per album
MAX_CAMBIOS = 100        # changed messages per poll
MAX_PAGINA_HASTA = 200   # page size when jumping to an old message (`antes` + `hasta`)
BUSCAR_VENTANA = 5000    # newest messages a search looks at
BUSCAR_MAX = 50
CITA_MAX = 120           # characters of a quoted text
ESCRIBIENDO_S = 7        # seconds a «typing» mark lives
ESCRIBIENDO_TOPE = 2000  # marks kept in memory at most
ALBUM_RE = re.compile(r"[A-Za-z0-9-]{8,36}")
CON_LUGAR = ("viaje_empezo", "viaje_cambio", "viaje_volvio", "etapa_cambio")   # who started, changed or went back to a trip / picked a stage by hand: {lugar, lugar_en}
MEMBRESIA = ("entro", "volvio", "renombro", "salio", "admin", "ruta", "crece", "fijo", *CON_LUGAR)   # «crece»/«fijo»: the trip grew with the person who joined / no longer changes. «ruta»: who chose the group route. Also who joined, left or became admin: about the group, not about activities (no sharing needed)


class Typing:
    """Who is typing, in memory (one instance of the service): {(group, user): expiry}. Thread-safe, bounded, with an injectable clock."""

    def __init__(self, clock=time.monotonic, ttl: float = ESCRIBIENDO_S, tope: int = ESCRIBIENDO_TOPE):
        self._clock, self._ttl, self._tope = clock, ttl, tope
        self._marcas: dict[tuple[int, int], float] = {}
        self._lock = threading.Lock()

    def _purgar(self, ahora_: float) -> None:
        for k in [k for k, v in self._marcas.items() if v <= ahora_]:
            del self._marcas[k]

    def marcar(self, gid: int, uid: int) -> None:
        with self._lock:
            ahora_ = self._clock()
            self._marcas.pop((gid, uid), None)   # re-inserted last: dicts keep insertion order, so the oldest marks come first
            if len(self._marcas) >= self._tope:
                self._purgar(ahora_)
            while len(self._marcas) >= self._tope:
                del self._marcas[next(iter(self._marcas))]
            self._marcas[(gid, uid)] = ahora_ + self._ttl

    def quitar(self, gid: int, uid: int) -> None:
        with self._lock:
            self._marcas.pop((gid, uid), None)

    def quienes(self, gid: int) -> list[int]:
        with self._lock:
            ahora_ = self._clock()
            self._purgar(ahora_)
            return [u for (g, u) in self._marcas if g == gid]


_typing_lock = threading.Lock()


def _typing(request: Request) -> Typing:
    estado = request.app.state
    with _typing_lock:
        if getattr(estado, "escribiendo", None) is None:
            estado.escribiendo = Typing()
        return estado.escribiendo


def _plano(texto: str) -> str:
    """Lower case without accents, for searching."""
    return "".join(c for c in unicodedata.normalize("NFKD", texto.casefold()) if not unicodedata.combining(c))


def linea_de_membresia(db: Session, grupo_id: int, usuario_id: int, tipo: str, extra: dict | None = None) -> None:
    """Adds the chat line «<name> joined / left the group / now manages the group». The caller commits. `usuario_id` is the person it is about
    (the row keeps only the id: the name is read when the chat is opened, and the line goes away with the account)."""
    if tipo not in MEMBRESIA:
        raise ValueError(tipo)
    db.add(ChatMensaje(grupo_id=grupo_id, autor_id=usuario_id, tipo="auto", dato={"tipo": tipo, **(extra or {})}))


def era_miembro(db: Session, grupo_id: int, usuario_id: int) -> bool:
    """True if the person already left this group once (their «salió» line is still in its chat)."""
    return any((m.dato or {}).get("tipo") == "salio" for m in db.scalars(
        select(ChatMensaje).where(ChatMensaje.grupo_id == grupo_id, ChatMensaje.autor_id == usuario_id, ChatMensaje.tipo == "auto")))


def linea_de_viaje(db: Session, grupo_id: int, usuario_id: int, dato: dict, clave: str) -> None:
    """The system line when someone joins a group whose trip is on its way: it grew («<name> joined: the trip now measures N km») or no longer
    changes. `dato` = {tipo: «crece»|«fijo», km?, pp?}. Idempotent by `clave`; the caller commits."""
    if dato.get("tipo") not in ("crece", "fijo"):
        raise ValueError(dato)
    if db.scalar(select(ChatMensaje.id).where(ChatMensaje.grupo_id == grupo_id, ChatMensaje.clave == clave)) is None:
        db.add(ChatMensaje(grupo_id=grupo_id, autor_id=usuario_id, tipo="auto", dato=dato, clave=clave[:120]))


def linea_de_ruta(db: Session, grupo_id: int, usuario_id: int | None, ruta: dict, rutas_en: dict | None, clave: str,
                  desde: dict | None = None) -> None:
    """Adds ONE system line when the group gets a route: «<name> chose the route: X» (`usuario_id`) or, when nobody chose, «The trip to X
    started (nobody had chosen)» (`usuario_id` None). `ruta`: {nombre} in Spanish; `rutas_en`: {nombre} in English (or None). Idempotent by `clave`;
    the caller commits. `desde` ({nombre, nombre_en}): the route the group had just finished, so the auto-start line says where they arrived."""
    if db.scalar(select(ChatMensaje.id).where(ChatMensaje.grupo_id == grupo_id, ChatMensaje.clave == clave)) is not None:
        return
    dato = {"tipo": "ruta" if usuario_id is not None else "ruta_auto", "lugar": ruta["nombre"], "lugar_en": (rutas_en or ruta)["nombre"]}
    if desde and usuario_id is None:
        dato |= {"desde": desde["nombre"], "desde_en": desde["nombre_en"]}
    db.add(ChatMensaje(grupo_id=grupo_id, autor_id=usuario_id, tipo="auto", dato=dato, clave=clave[:120]))


def linea_de_eleccion(db: Session, grupo_id: int, usuario_id: int, tipo: str, lugar: dict, clave: str) -> None:
    """ONE system line when a person starts, changes or goes back to a trip of the group, or picks another stage by hand
    (`tipo` in `CON_LUGAR`; `lugar` = {es, en}). Idempotent by `clave`; the caller commits. A system line never sends a push."""
    if tipo not in CON_LUGAR:
        raise ValueError(tipo)
    if db.scalar(select(ChatMensaje.id).where(ChatMensaje.grupo_id == grupo_id, ChatMensaje.clave == clave[:120])) is None:
        db.add(ChatMensaje(grupo_id=grupo_id, autor_id=usuario_id, tipo="auto", dato={"tipo": tipo, "lugar": lugar["es"], "lugar_en": lugar["en"]},
                           clave=clave[:120]))


def texto_auto(dato, idioma: str, nombre: str | None = None) -> str | None:
    """Texto de un aviso automático desde su `dato` ({tipo, km?, lugar?}); None si el tipo no se conoce o falta lo necesario."""
    if not isinstance(dato, dict) or dato.get("tipo") not in TIPOS_AUTO:
        return None
    tipo = dato["tipo"]
    if tipo not in _SIN_AUTOR and tipo != "salio_cuenta" and not nombre:
        return None
    vars = {"nombre": nombre or ""}
    seg = dato.get("tiempo_s")
    if tipo == "carrera" and isinstance(seg, int) and seg > 0 and isinstance(dato.get("km"), (int, float)):
        # race day names the race, the distance and the time: «Daniela corrió su carrera: 10 km en 1:01:00»
        tiempo = f"{seg // 3600}:{seg % 3600 // 60:02d}:{seg % 60:02d}" if seg >= 3600 else f"{seg // 60}:{seg % 60:02d}"
        return i18n.t("chat.auto.carrera_tiempo", idioma, nombre=nombre, km=f"{round(dato['km'], 1):g}", tiempo=tiempo)
    if tipo == "renombro":   # {nombre: the new group name}
        vars["grupo"] = str(dato.get("nombre") or "")[:60]
        if not vars["grupo"]:
            return None
    if tipo in ("crece", "fijo") and dato.get("vuelve"):   # someone who had left and is back: «<name> is back…»
        tipo = f"{tipo}_vuelve"
    if tipo in ("crece", "crece_vuelve"):   # {km: the new length of the trip, pp: km per person}
        try:
            vars["km"], vars["pp"] = f"{float(dato.get('km')):g}", f"{float(dato.get('pp')):g}"
        except (TypeError, ValueError):
            return None
    if tipo in ("corrida", "caminata", "carrera"):
        try:
            vars["km"] = f"{float(dato.get('km')):.1f}"
        except (TypeError, ValueError):
            return None
    if tipo in _SIN_AUTOR or tipo == "ruta" or tipo in CON_LUGAR:
        lugar = str((dato.get("lugar_en") if idioma == "en" else None) or dato.get("lugar") or "")[:80]
        if not lugar:
            return None
        vars["lugar"] = lugar
    if tipo == "ruta_auto" and dato.get("desde"):
        vars["desde"] = str((dato.get("desde_en") if idioma == "en" else None) or dato["desde"])[:80]
        return i18n.t("chat.auto.ruta_auto_desde", idioma, **vars)
    if tipo == "premio":   # dances B7: {zona, clave}; the text names the dance, the pet or the gold stamp of the zone
        zona, clave = dato.get("zona"), dato.get("clave")
        if zona not in premios.zonas() or clave not in ("baile1", "baile2", "baile3", "mascota", "oro", *premios_motor.ROPA):
            return None
        if clave in premios_motor.ROPA:   # a piece of clothing won by number of stamps (Baja California)
            cosa = i18n.t(f"viaje.cosa.{premios_motor.COSA_DE_ROPA[zona][clave]}", idioma)
            return i18n.t("chat.auto.premio_ropa", idioma, nombre=nombre, cosa=cosa)
        if clave.startswith("baile"):
            return i18n.t("chat.auto.premio_baile", idioma, nombre=nombre, baile=i18n.t(f"monito.baile.{zona}", idioma, n=clave[-1]))
        return i18n.t(f"chat.auto.premio_{clave}", idioma, nombre=nombre, zona=datos_viaje.cargar(zona, idioma)["corto"])
    if tipo in ("corrida", "caminata") and dato.get("ayer"):
        return i18n.t(f"chat.auto.{tipo}_ayer", idioma, **vars)
    return i18n.t(f"chat.auto.{tipo}", idioma, **vars)


def auto(db: Session, autor_id: int | None, grupo_ids: list[int] | None, dato: dict, clave: str) -> int:
    """Escribe un aviso automático en el chat. Con `autor_id`: en cada grupo suyo (o de `grupo_ids`) donde no está en pausa, y solo
    si comparte actividades. Sin autor (ciudad, llegada): en los `grupo_ids` dados. Idempotente por (grupo, `clave`); la clave de un
    aviso de persona debe llevar su id (las de `celebraciones` se repiten entre personas). Devuelve cuántos escribió; nunca lanza."""
    try:
        if autor_id is None:
            gids = list(grupo_ids or [])
        else:
            autor = db.get(Usuario, autor_id)
            if autor is None or autor.borrado is not None or not autor.compartir_actividades:
                return 0
            q = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == autor_id, MiembroGrupo.pausado.is_(False))
            if grupo_ids is not None:
                q = q.where(MiembroGrupo.grupo_id.in_(grupo_ids))
            gids = list(db.scalars(q))
        if not gids or not isinstance(dato, dict) or dato.get("tipo") not in TIPOS_AUTO:
            return 0
        clave = clave[:120]
        hechos = 0
        ya = set(db.scalars(select(ChatMensaje.grupo_id).where(ChatMensaje.clave == clave, ChatMensaje.grupo_id.in_(gids))))
        for gid in gids:
            if gid in ya:
                continue
            try:
                with db.begin_nested():
                    db.add(ChatMensaje(grupo_id=gid, autor_id=autor_id, tipo="auto", dato=dato, clave=clave))
                hechos += 1
            except IntegrityError:   # otra petición la escribió a la vez
                pass
        db.commit()
        return hechos
    except Exception as e:   # noqa: BLE001
        deshacer(db, "chat: automático", e, log)
        return 0


def _err(request: Request, clave: str, status: int):
    return JSONResponse({"error": i18n.t(f"chat.err.{clave}", request.state.idioma), "codigo": clave}, status_code=status)


_pila = menciones.pila


def _miembro(db: Session, usuario: Usuario, gid: int) -> MiembroGrupo | None:
    return db.scalar(select(MiembroGrupo).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.usuario_id == usuario.id))


def _leido(db: Session, gid: int, uid: int) -> ChatLeido:
    fila = db.scalar(select(ChatLeido).where(ChatLeido.grupo_id == gid, ChatLeido.usuario_id == uid))
    if fila is None:
        fila = ChatLeido(grupo_id=gid, usuario_id=uid, ultimo_id=0)
        try:
            with db.begin_nested():
                db.add(fila)
        except IntegrityError:   # otra petición de la misma persona la creó a la vez
            fila = db.scalar(select(ChatLeido).where(ChatLeido.grupo_id == gid, ChatLeido.usuario_id == uid))
    return fila


def _json(request: Request, usuario: Usuario, admin: bool, m: ChatMensaje, autores: dict, fotos: set, reacc: dict,
          noms: dict | None = None, citas: dict | None = None) -> dict | None:
    idioma = request.state.idioma
    if m.tipo == "auto":
        if m.borrado:
            return None
        autor = autores.get(m.autor_id)
        if m.autor_id is not None and (autor is None or not (autor.compartir_actividades or (m.dato or {}).get("tipo") in MEMBRESIA)):
            return None
        texto = texto_auto(m.dato, idioma, _pila(autor) if autor else None)
        if texto is None:
            return None
        url = (m.dato or {}).get("url")
        return {"id": m.id, "tipo": "auto", "texto": texto, "url": url if isinstance(url, str) and url.startswith("/") else None,
                "creado": m.creado.isoformat()}
    autor = None if m.borrado else autores.get(m.autor_id)
    texto, tramos = (None, []) if m.borrado else menciones.armar(m.texto, noms or {}, idioma, usuario.id)
    editable = (m.autor_id == usuario.id and not m.borrado and (m.texto or m.foto_clave)
                and ahora() < m.creado + timedelta(minutes=EDITAR_MIN))
    return {"id": m.id, "tipo": "persona", "yo": m.autor_id == usuario.id,
            "autor": None if autor is None else {"id": autor.id, "nombre": _pila(autor),
                                                  "foto": grupos.url_foto(autor.id, fotos[autor.id]) if autor.id in fotos else None},
            "texto": texto, **({"menciones": tramos} if tramos else {}), "borrado": bool(m.borrado), "creado": m.creado.isoformat(),
            **({"foto": {"url": f"/api/grupos/{m.grupo_id}/chat/foto/{m.id}", "ancho": m.foto_ancho, "alto": m.foto_alto}}
               if m.foto_clave and not m.borrado else {}),
            "reacciones": [] if m.borrado else reacc.get(m.id, []),
            "puede_borrar": not m.borrado and (admin or m.autor_id == usuario.id),
            **({"editado": True} if m.editado is not None and not m.borrado else {}),
            **({"editable_hasta": (m.creado + timedelta(minutes=EDITAR_MIN)).isoformat()} if editable else {}),
            **({"album": m.album} if m.album and not m.borrado else {}),
            **({"respuesta": (citas or {}).get(m.respuesta_a) or {"id": m.respuesta_a, "oculto": True}}
               if m.respuesta_a is not None and not m.borrado else {})}


def _cita(o: ChatMensaje | None, rid: int, usuario: Usuario, gid: int, ocultos: Hidden, autores: dict, noms: dict, idioma: str) -> dict:
    """The quoted original as the viewer may see it: `{id, oculto: true}` when it is gone, from another group, an automatic line or
    something the viewer blocked or reported; otherwise `{id, yo, autor, texto, foto, borrado}`."""
    if o is None or o.grupo_id != gid or o.tipo != "persona" or ocultos.message(o):
        return {"id": rid, "oculto": True}
    if o.borrado:
        return {"id": o.id, "yo": o.autor_id == usuario.id, "autor": None, "texto": "", "foto": False, "borrado": True}
    autor = autores.get(o.autor_id)
    texto = menciones.armar(o.texto, noms, idioma, usuario.id)[0] or ""
    return {"id": o.id, "yo": o.autor_id == usuario.id, "autor": None if autor is None else {"id": autor.id, "nombre": _pila(autor)},
            "texto": texto if len(texto) <= CITA_MAX else texto[:CITA_MAX - 1].rstrip() + "…", "foto": bool(o.foto_clave), "borrado": False}


def _nombres_premio(nombres: list[str], idioma: str) -> str:
    """The people of a joined prize line: up to three by name («Ana, Beto y Cris»), more as «Rosa, Jesús y 3 más» (the first two and how many are left)."""
    if len(nombres) <= 3:
        return _lista_nombres(nombres, idioma)
    return i18n.t("chat.auto.nombres_mas", idioma, nombres=", ".join(nombres[:2]), n=len(nombres) - 2)


def juntar_bailes(db: Session, gid: int, filas: list[ChatMensaje], idioma: str, activos: set[int] | None = None, ver=None) -> dict:
    """The prize lines (dances and pieces of clothing) of the same prize become ONE line, so a group that wins together does not fill the chat with N
    notices: when every active member won it, «Todos ganaron un baile nuevo: Jarana 1»; when only some did, «Rosa, Jesús y 3 más ganaron un baile nuevo:
    Jarana 1» naming those whose line the viewer can see (`ver(message)`: someone who does not share activities or is blocked is not named and never makes it «Todos»).
    Lines of members for whom the prize is not new from THIS group's trip (it came from another trip, or they put 0 km in this one) are hidden and do
    not count: «Todos» is said only when every active member really earned it here.
    -> {message id: None (hidden) | text (the last line of the set, said for all)}; empty when nobody won the same prize twice."""
    if activos is None:
        activos = {u for (u,) in db.execute(select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == gid, MiembroGrupo.pausado.is_(False)))}
    ver = ver or (lambda m: True)
    por_premio: dict[tuple, list[ChatMensaje]] = {}
    mudos_de: dict[int, set] = {}
    salida: dict = {}
    for m in filas:
        d = m.dato if isinstance(m.dato, dict) else {}
        if m.tipo == "auto" and not m.borrado and d.get("tipo") == "premio" and d.get("clave") in ("mascota", "oro") and m.autor_id:
            if m.autor_id not in mudos_de:   # a pet or gold stamp won by a trip where they put in 0 km is not announced (also old lines)
                mudos_de[m.autor_id] = premios.silenciados(db, m.autor_id)[0]
            if (d.get("zona"), d.get("clave")) in mudos_de[m.autor_id]:
                salida[m.id] = None
        if m.tipo == "auto" and not m.borrado and d.get("tipo") == "premio" and m.autor_id and (
                str(d.get("clave")).startswith("baile") or d.get("clave") in premios_motor.ROPA):
            por_premio.setdefault((d.get("zona"), d.get("clave")), []).append(m)
    memo: dict[int, tuple[dict, set]] = {}

    def ganado_aqui(uid: int, zona: str, clave: str) -> bool:
        if uid not in memo:
            memo[uid] = (premios.origenes_de_premios(db, uid), premios.silenciados(db, uid)[0])
        origenes, mudos = memo[uid]
        return origenes.get((zona, clave), f"g{gid}") == f"g{gid}" and (zona, clave) not in mudos

    for (zona, clave), todos in por_premio.items():
        msgs = [m for m in todos if ganado_aqui(m.autor_id, zona, clave)]
        for m in todos:
            if m not in msgs:
                salida[m.id] = None
        if zona not in premios.zonas():
            continue
        msgs = [m for m in msgs if ver(m)]
        if len(msgs) < 2:
            continue
        ropa = clave in premios_motor.ROPA
        if ropa and clave not in premios_motor.COSA_DE_ROPA.get(zona, {}):
            continue
        cosa = i18n.t(f"viaje.cosa.{premios_motor.COSA_DE_ROPA[zona][clave]}", idioma) if ropa else i18n.t(f"monito.baile.{zona}", idioma, n=clave[-1])
        tipo = "ropa" if ropa else "baile"
        if {m.autor_id for m in msgs} == activos and len(activos) >= 2:
            texto = i18n.t(f"chat.auto.premio_{tipo}_todos", idioma, **({"cosa": cosa} if ropa else {"baile": cosa}))
        else:
            quienes = {u.id: u for u in db.scalars(select(Usuario).where(Usuario.id.in_({m.autor_id for m in msgs}), Usuario.borrado.is_(None)))}
            nombres = list(dict.fromkeys(_pila(quienes[m.autor_id]) for m in msgs if m.autor_id in quienes))
            if len(nombres) < 2:
                continue
            texto = i18n.t(f"chat.auto.premio_{tipo}_varios", idioma, nombres=_nombres_premio(nombres, idioma), **({"cosa": cosa} if ropa else {"baile": cosa}))
        for m in msgs[:-1]:
            salida[m.id] = None
        salida[msgs[-1].id] = texto
    return salida


def entradas_repetidas(filas: list[ChatMensaje]) -> set[int]:
    """Ids of the «<name> joined the group» lines that sit right beside the «joined: the trip now measures…» / «no longer changes» line of the
    same person (a join wrote both within the same second): the trip line already says «joined», so the plain one is not shown. Old rows too."""
    viaje = [m for m in filas if m.tipo == "auto" and isinstance(m.dato, dict) and m.dato.get("tipo") in ("crece", "fijo") and m.autor_id]
    return {m.id for m in filas if m.tipo == "auto" and isinstance(m.dato, dict) and m.dato.get("tipo") in ("entro", "volvio") and m.autor_id
            and any(o.autor_id == m.autor_id and abs((o.creado - m.creado).total_seconds()) <= 60 for o in viaje)}


def _lista_nombres(nombres: list[str], idioma: str) -> str:
    """«Maru», «Maru y Gaby», «Maru, Gaby y Toño»."""
    y = i18n.t("chat.auto.y", idioma)
    return nombres[0] if len(nombres) == 1 else f"{', '.join(nombres[:-1])} {y} {nombres[-1]}"


def juntar_actividades(items: list[dict], idioma: str, hoy) -> dict:
    """The automatic walk/run lines of ONE day become ONE digest that leads with the newest news and sits where the newest line is (so each new
    activity rewrites it and moves it to the end of the chat): «Chuy caminó 2.2 km · hoy también Paty y Sofi · 13.4 km en total»; tap to see each one.
    `items` (oldest first): [{id, nombre, km, dia (date), texto}]. -> {message id: None (hidden) | {texto, detalle: [each line]}}, the digest on the
    LAST line of each day with two or more. Pure; arrivals, entries and prizes never come here."""
    por_dia: dict = {}
    for it in items:
        por_dia.setdefault(it["dia"], []).append(it)
    salida: dict = {}
    for dia, lista in por_dia.items():
        if len(lista) < 2:
            continue
        ultimo = lista[-1]
        otros = list(dict.fromkeys(i["nombre"] for i in reversed(lista[:-1]) if i["nombre"] != ultimo["nombre"]))   # newest first
        total = f"{sum(i['km'] for i in lista):.1f}"
        if otros:
            cuando = premios.cuando_de(dia, hoy, idioma) or i18n.t("chat.auto.juntos_hoy", idioma)
            texto = i18n.t("chat.auto.juntos_tambien", idioma, ultimo=ultimo["texto"], cuando=cuando, nombres=_lista_nombres(otros, idioma), km=total)
        else:
            texto = i18n.t("chat.auto.juntos_solo", idioma, ultimo=ultimo["texto"], km=total)
        for i in lista[:-1]:
            salida[i["id"]] = None
        salida[ultimo["id"]] = {"texto": texto, "detalle": [i["texto"] for i in lista]}
    return salida


def _armar(db: Session, request: Request, usuario: Usuario, gid: int, admin: bool, filas: list[ChatMensaje], ocultos: Hidden | None = None) -> list[dict]:
    """The lines of the chat for `usuario`: the km stored in each automatic line come out in the viewer's unit."""
    with i18n.usar_unidad(usuario.unidades):
        return _armar_en(db, request, usuario, gid, admin, filas, ocultos)


def _armar_en(db: Session, request: Request, usuario: Usuario, gid: int, admin: bool, filas: list[ChatMensaje], ocultos: Hidden | None = None) -> list[dict]:
    ocultos = ocultos or hidden_for(db, usuario.id)   # what this person reported or blocked: gone for them only
    originales = _originales(db, filas)
    ids_autor = {m.autor_id for m in filas if m.autor_id is not None} | {o.autor_id for o in originales.values() if o.autor_id is not None}
    autores = {u.id: u for u in db.scalars(select(Usuario).where(Usuario.id.in_(ids_autor), Usuario.borrado.is_(None)))} if ids_autor else {}
    fotos = grupos.con_foto(db, list(ids_autor)) if ids_autor else {}
    pausados = {u for (u,) in db.execute(select(MiembroGrupo.usuario_id).where(
        MiembroGrupo.grupo_id == gid, MiembroGrupo.pausado.is_(True)))}
    cuenta: dict[int, dict[str, list[int]]] = {}
    if filas:
        for mid, emoji, uid in db.execute(select(ChatReaccion.mensaje_id, ChatReaccion.emoji, ChatReaccion.usuario_id)
                                          .where(ChatReaccion.mensaje_id.in_([m.id for m in filas])).order_by(ChatReaccion.id)):
            if emoji in EMOJIS and uid not in ocultos.people:
                cuenta.setdefault(mid, {}).setdefault(emoji, []).append(uid)
    quienes = {u for por_emoji in cuenta.values() for lista in por_emoji.values() for u in lista}
    nombres_de = {u.id: u for u in db.scalars(select(Usuario).where(Usuario.id.in_(quienes), Usuario.borrado.is_(None)))} if quienes else {}
    fotos_de = grupos.con_foto(db, list(nombres_de)) if nombres_de else {}
    reacc = {mid: [{"emoji": e, "n": len(c[e]), "mia": usuario.id in c[e],
                    "quien": [{"id": u, "nombre": _pila(nombres_de[u]), "yo": u == usuario.id,
                               "foto": grupos.url_foto(u, fotos_de[u]) if u in fotos_de else None} for u in c[e] if u in nombres_de]}
                   for e in EMOJIS if e in c] for mid, c in cuenta.items()}
    textos = [m.texto for m in filas if m.tipo == "persona" and not m.borrado] + [o.texto for o in originales.values() if not o.borrado]
    noms = menciones.nombres(db, gid, set().union(*(menciones.ids_de(t) for t in textos)) - ocultos.people)
    idioma = request.state.idioma
    citas = {rid: _cita(o, rid, usuario, gid, ocultos, autores, noms, idioma) for rid, o in originales.items()}
    def se_ve(m: ChatMensaje) -> bool:   # the line the viewer would see: its author shares activities and is not blocked or reported
        autor = autores.get(m.autor_id)
        return autor is not None and autor.compartir_actividades and not ocultos.message(m)
    juntos = juntar_bailes(db, gid, [m for m in filas if m.autor_id not in pausados], request.state.idioma, ver=se_ve)
    juntos |= {i: None for i in entradas_repetidas(filas)}
    visibles = []
    for m in sorted(filas, key=lambda x: (x.creado, x.id)):   # strictly by time: a line written late but dated earlier goes where it happened
        if (m.tipo == "auto" and m.autor_id in pausados) or ocultos.message(m) or (m.id in juntos and juntos[m.id] is None):
            continue
        j = _json(request, usuario, admin, m, autores, fotos, reacc, noms, citas)
        if j is not None:
            visibles.append((m, {**j, "texto": juntos[m.id]} if juntos.get(m.id) else j))
    # the walks and runs of the same day join in one line (arrivals, entries and prizes stay apart)
    crudo = crudo_de(db, usuario)   # the day is the viewer's LOCAL one (as in the trip code), not the UTC date of `creado`
    zona = hora.zona_de(crudo)
    candidatos = [{"id": m.id, "nombre": _pila(autores[m.autor_id]), "km": float(m.dato["km"]),
                   "dia": hora.local(m.creado, zona).date() - timedelta(days=1 if m.dato.get("ayer") else 0), "texto": j["texto"]}
                  for m, j in visibles if m.tipo == "auto" and isinstance(m.dato, dict) and m.dato.get("tipo") in ("corrida", "caminata")
                  and m.autor_id in autores and isinstance(m.dato.get("km"), (int, float))]
    unidos = juntar_actividades(candidatos, request.state.idioma, hora.hoy_de(ahora(), crudo))
    salida = []
    for m, j in visibles:
        if m.id in unidos and unidos[m.id] is None:
            continue
        salida.append({**j, **unidos[m.id]} if unidos.get(m.id) else j)
    return salida


def _originales(db: Session, filas: list[ChatMensaje]) -> dict[int, ChatMensaje]:
    """The messages quoted by `filas`, in one query ({id: row}; a quoted message that no longer exists is absent)."""
    ids = {m.respuesta_a for m in filas if m.respuesta_a is not None and m.tipo == "persona" and not m.borrado}
    return {o.id: o for o in db.scalars(select(ChatMensaje).where(ChatMensaje.id.in_(ids)))} if ids else {}


def _fijado(db: Session, request: Request, usuario: Usuario, gid: int, ocultos: Hidden) -> dict | None:
    """The pinned message as `{id, yo, autor, texto, foto}`, or None when nothing is pinned or the viewer must not see it."""
    pin = db.scalar(select(Grupo.chat_fijado).where(Grupo.id == gid))
    if pin is None:
        return None
    o = db.get(ChatMensaje, pin)
    if o is None or o.grupo_id != gid or o.tipo != "persona" or o.borrado or ocultos.message(o):
        return None
    autor = db.scalar(select(Usuario).where(Usuario.id == o.autor_id, Usuario.borrado.is_(None))) if o.autor_id is not None else None
    noms = menciones.nombres(db, gid, menciones.ids_de(o.texto) - ocultos.people)
    cita = _cita(o, pin, usuario, gid, ocultos, {autor.id: autor} if autor else {}, noms, request.state.idioma)
    cita.pop("borrado", None)
    return cita


def sin_leer(db: Session, usuario_id: int, grupo_ids: list[int]) -> dict[int, int]:
    """Mensajes de persona de otros, no borrados, que la persona aún no lee, por grupo (una consulta). Sin renglón de leído,
    cuentan solo los posteriores a su ingreso al grupo. Los automáticos no cuentan. Tampoco cuenta lo que esa persona no ve (reportado o de alguien bloqueado)."""
    out = {g: 0 for g in grupo_ids}
    if not grupo_ids:
        return out
    L, M = ChatLeido, MiembroGrupo
    q = (select(ChatMensaje.grupo_id, sa.func.count())
         .join(M, sa.and_(M.grupo_id == ChatMensaje.grupo_id, M.usuario_id == usuario_id))
         .outerjoin(L, sa.and_(L.grupo_id == ChatMensaje.grupo_id, L.usuario_id == usuario_id))
         .where(ChatMensaje.grupo_id.in_(grupo_ids), ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False),
                sa.or_(ChatMensaje.autor_id.is_(None), ChatMensaje.autor_id != usuario_id),
                sa.or_(sa.and_(L.id.isnot(None), ChatMensaje.id > L.ultimo_id),
                       sa.and_(L.id.is_(None), ChatMensaje.creado > M.unido)))
         .group_by(ChatMensaje.grupo_id))
    ocultos = hidden_for(db, usuario_id)
    if ocultos.chat:
        q = q.where(ChatMensaje.id.not_in(ocultos.chat))
    if ocultos.people:
        q = q.where(sa.or_(ChatMensaje.autor_id.is_(None), ChatMensaje.autor_id.not_in(ocultos.people)))
    for g, n in db.execute(q):
        out[g] = n
    return out


def ultimos(db: Session, request: Request, usuario: Usuario, grupo_ids: list[int], n: int = 20) -> dict[int, list[dict]]:
    """Los últimos `n` (20: los que muestra expandido; cerrado se ven los últimos 5) visibles de cada grupo (armados con `_armar`; una consulta por grupo, pocas filas) para el chat chiquito de
    las tarjetas de Viajes. No toca `visto` ni `leido`: ver no marca leído."""
    out = {}
    ocultos = hidden_for(db, usuario.id)
    for gid in grupo_ids:
        filas = list(db.scalars(select(ChatMensaje).where(ChatMensaje.grupo_id == gid).order_by(ChatMensaje.id.desc()).limit(3 * n)))[::-1]
        msgs = _armar(db, request, usuario, gid, False, filas, ocultos)[-n:]
        out[gid] = msgs   # con foto, el chat chiquito pinta la miniatura y el texto tal cual (el «📷» queda para los avisos)
    return out


def ultimo_por_grupo(db: Session, grupo_ids: list[int]) -> dict[int, datetime]:
    """Cuándo fue el último mensaje (cualquiera) de cada grupo, en una sola consulta agrupada."""
    if not grupo_ids:
        return {}
    return {g: f for g, f in db.execute(select(ChatMensaje.grupo_id, sa.func.max(ChatMensaje.creado))
                                        .where(ChatMensaje.grupo_id.in_(grupo_ids)).group_by(ChatMensaje.grupo_id))}


class Directo:
    """Stands in for `MiembroGrupo` in a direct conversation (there are no member rows): nobody is admin, and the mute lives in `chat_leido`."""
    rol = "miembro"

    def __init__(self, db: Session, usuario_id: int, chat_id: int, persona: Usuario):
        self._db, self.usuario_id, self.grupo_id, self.persona = db, usuario_id, chat_id, persona

    @property
    def chat_silenciado(self) -> bool:
        fila = self._db.scalar(select(ChatLeido).where(ChatLeido.grupo_id == self.grupo_id, ChatLeido.usuario_id == self.usuario_id))
        return bool(fila is not None and fila.silenciado)

    @chat_silenciado.setter
    def chat_silenciado(self, valor: bool) -> None:
        _leido(self._db, self.grupo_id, self.usuario_id).silenciado = bool(valor)


def _entrada(db: Session, usuario, gid: int):
    """(None, miembro) o (respuesta de error, None). The single door of every chat route: a member of the group or, for a direct conversation,
    one of the two people of an accepted friendship (`Directo`); everyone else gets 404."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401), None
    m = _miembro(db, usuario, gid)
    if m is None:
        otro = amigos.otra_persona_del_chat(db, usuario, gid)
        if otro is None:
            return JSONResponse({"error": "No encontrado."}, status_code=404), None
        m = Directo(db, usuario.id, gid, otro)
    return None, m


@router.get("/api/grupos/{gid}/chat")
def api_chat(gid: int, request: Request, despues: int | None = None, antes: int | None = None, hasta: int | None = None,
             previa: int = 0, cambios: str | None = None, escribiendo: int = 0, usuario=Depends(actual), db: Session = Depends(get_db)):
    """`previa=1`: petición adelantada (la página del grupo la pide al montarse): no cuenta como presencia, no toca `visto`, no marca «escribiendo».
    `despues=ID&cambios=RELOJ`: also the messages with id <= ID that changed since then. `escribiendo=1`: «I am typing» (7 s in memory).
    `antes=ID&hasta=ID2`: up to 200 messages with ID2 <= id < ID (to jump to an old message)."""
    err, miembro = _entrada(db, usuario, gid)
    if err is not None:
        return err
    reloj = ahora()
    desde_cambios = None
    if despues is not None and cambios:
        try:
            desde_cambios = datetime.fromisoformat(cambios)
        except ValueError:
            return _err(request, "invalido", 400)
        if desde_cambios.tzinfo is not None:
            desde_cambios = desde_cambios.astimezone(timezone.utc).replace(tzinfo=None)
    q = select(ChatMensaje).where(ChatMensaje.grupo_id == gid)
    anteriores = False
    if despues is not None:
        filas = list(db.scalars(q.where(ChatMensaje.id > despues).order_by(ChatMensaje.id).limit(200)))
    elif antes is not None and hasta is not None:
        filas = list(db.scalars(q.where(ChatMensaje.id < antes, ChatMensaje.id >= hasta).order_by(ChatMensaje.id.desc()).limit(MAX_PAGINA_HASTA + 1)))
        anteriores = len(filas) > MAX_PAGINA_HASTA or (
            bool(filas) and db.scalar(select(ChatMensaje.id).where(ChatMensaje.grupo_id == gid, ChatMensaje.id < min(f.id for f in filas)).limit(1)) is not None)
        filas = filas[:MAX_PAGINA_HASTA][::-1]
    else:
        if antes is not None:
            q = q.where(ChatMensaje.id < antes)
        filas = list(db.scalars(q.order_by(ChatMensaje.id.desc()).limit(POR_PAGINA + 1)))
        anteriores = len(filas) > POR_PAGINA
        filas = filas[:POR_PAGINA][::-1]
    ocultos = hidden_for(db, usuario.id)
    admin = grupos.admin_de(db.get(Grupo, gid), miembro)
    mensajes = _armar(db, request, usuario, gid, admin, filas, ocultos)
    cambiados = None
    if desde_cambios is not None:
        cambiados = _cambiados(db, request, usuario, gid, admin, ocultos, despues, desde_cambios - timedelta(seconds=2))
    if escribiendo and not previa:
        _typing(request).marcar(gid, usuario.id)
    leido = None
    if previa:
        fila = db.scalar(select(ChatLeido).where(ChatLeido.grupo_id == gid, ChatLeido.usuario_id == usuario.id))
        leido = fila.ultimo_id if fila is not None else None   # para el globito de sin leer; sin renglón, el cliente usa la lista
    else:
        fila = _leido(db, gid, usuario.id)
        if fila.visto is None or fila.visto < ahora() - timedelta(seconds=VISTO_CADA_S):   # presencia sin escribir en cada sondeo
            fila.visto = ahora()
    db.commit()
    directo = isinstance(miembro, Directo)
    otros = [] if directo else db.scalars(select(Usuario).join(MiembroGrupo, MiembroGrupo.usuario_id == Usuario.id).where(
        MiembroGrupo.grupo_id == gid, Usuario.id != usuario.id, Usuario.borrado.is_(None), Usuario.id.not_in(ocultos.people)).order_by(Usuario.id)).all()   # header and mention picker: never a blocked or reported person (a direct chat has no mentions)
    con_foto = grupos.con_foto(db, [u.id for u in otros]) if otros else {}
    miembros = [{"id": u.id, "nombre": _pila(u), "foto": grupos.url_foto(u.id, con_foto[u.id]) if u.id in con_foto else None} for u in otros]
    escriben = [u for u in _typing(request).quienes(gid) if u != usuario.id and u not in ocultos.people]
    if directo:
        nombres_escriben = {miembro.persona.id: _pila(miembro.persona)} if miembro.persona.id in escriben else {}
    else:
        nombres_escriben = {u.id: _pila(u) for u in db.scalars(select(Usuario).join(MiembroGrupo, MiembroGrupo.usuario_id == Usuario.id).where(
            MiembroGrupo.grupo_id == gid, Usuario.id.in_(escriben), Usuario.borrado.is_(None)))} if escriben else {}
    salida = {"mensajes": mensajes, "miembros": miembros, "anteriores": anteriores, "silenciado": bool(miembro.chat_silenciado), "yo": usuario.id,
              "emojis": list(EMOJIS), "max": MAX_TEXTO, "leido": leido, "reloj": reloj.isoformat(),
              "fijado": _fijado(db, request, usuario, gid, ocultos), "escribiendo": [nombres_escriben[u] for u in escriben if u in nombres_escriben]}
    if cambiados is not None:
        salida["cambios"] = cambiados
    if directo:   # who is on the other side (the screen paints it in the header)
        salida["directo"] = {"persona": amigos._persona(miembro.persona, amigos._fotos_visibles(db, usuario, [miembro.persona.id]))}
    return salida


def _cambiados(db: Session, request: Request, usuario: Usuario, gid: int, admin: bool, ocultos: Hidden, tope_id: int, desde: datetime) -> list[dict]:
    """The messages with id <= `tope_id` edited, deleted, reacted to or pinned since `desde`, armed like any other (what `_armar` hides stays
    hidden). A deleted automatic line comes as a bare `{id, tipo: "auto", borrado: true}` so the screen can drop it."""
    filas = list(db.scalars(select(ChatMensaje).where(ChatMensaje.grupo_id == gid, ChatMensaje.id <= tope_id, ChatMensaje.cambiado > desde)
                            .order_by(ChatMensaje.id).limit(MAX_CAMBIOS)))
    armados = _armar(db, request, usuario, gid, admin, filas, ocultos)
    vistos = {j["id"] for j in armados}
    armados += [{"id": m.id, "tipo": "auto", "borrado": True} for m in filas
                if m.tipo == "auto" and m.borrado and m.id not in vistos and not ocultos.message(m)]
    return armados


@router.post("/api/grupos/{gid}/chat")
def api_enviar(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db),
               settings=Depends(get_settings)):
    err, miembro = _entrada(db, usuario, gid)
    if err is not None:
        return err
    texto = str(form.get("texto", "")).strip()
    archivo = form.get("foto")
    crudo = archivo.file.read(fotos_chat.MAX_BYTES + 1) if archivo is not None and getattr(archivo, "filename", "") else b""
    if not texto and not crudo:
        return _err(request, "vacio", 400)
    if len(texto) > MAX_TEXTO:
        return _err(request, "largo", 400)
    if text_filter.blocked(texto):
        return _err(request, "filtro", 400)
    ocultos = hidden_for(db, usuario.id)
    texto, mencionados = menciones.validar(db, gid, texto, excluir=ocultos.blocked)   # nobody blocked (either way) can be mentioned
    respuesta_a = None
    pedido = str(form.get("respuesta_a", "")).strip()
    if pedido:
        citado = _mensaje(db, gid, int(pedido)) if pedido.isdigit() and len(pedido) < 12 else None
        if citado is None or citado.tipo != "persona" or citado.borrado or ocultos.message(citado):
            return _err(request, "respuesta", 400)
        respuesta_a = citado.id
    album, primera_del_album = str(form.get("album", "")).strip() or None, True
    if album and crudo:
        previos = db.scalars(select(ChatMensaje.autor_id).where(ChatMensaje.grupo_id == gid, ChatMensaje.album == album)).all()
        if not ALBUM_RE.fullmatch(album) or len(previos) >= MAX_ALBUM or any(a != usuario.id for a in previos):
            return _err(request, "album", 400)
        primera_del_album = not previos
    else:
        album = None
    recientes = db.scalar(select(sa.func.count()).select_from(ChatMensaje).where(
        ChatMensaje.autor_id == usuario.id, ChatMensaje.tipo == "persona", ChatMensaje.creado > ahora() - timedelta(minutes=1)))
    if recientes >= MAX_POR_MINUTO:
        return _err(request, "tope", 429)
    foto = None
    if crudo:
        hoy = db.scalar(select(sa.func.count()).select_from(ChatMensaje).where(
            ChatMensaje.autor_id == usuario.id, ChatMensaje.foto_ancho.isnot(None), ChatMensaje.creado > ahora() - timedelta(days=1)))
        if hoy >= MAX_FOTOS_DIA:
            return _err(request, "foto_dia", 429)
        try:
            jpeg, ancho, alto = fotos_chat.recodificar(crudo)
        except fotos_chat.FotoInvalida as e:
            return _err(request, e.args[0], 400)
        db.commit()   # suelta la conexión antes de la red (GCS)
        foto = (fotos_chat.guardar(settings, gid, jpeg), ancho, alto)
    m = ChatMensaje(grupo_id=gid, autor_id=usuario.id, tipo="persona", texto=texto or None, respuesta_a=respuesta_a, album=album)
    if foto:
        m.foto_clave, m.foto_ancho, m.foto_alto = foto
    try:
        db.add(m)
        db.flush()
    except Exception:
        db.rollback()
        if foto:
            fotos_chat.borrar(settings, gid, foto[0])
        raise
    _leido(db, gid, usuario.id).ultimo_id = max(_leido(db, gid, usuario.id).ultimo_id, m.id)   # lo propio no cuenta como sin leer
    db.commit()
    _typing(request).quitar(gid, usuario.id)
    respuesta = _armar(db, request, usuario, gid, grupos.admin_de(db.get(Grupo, gid), miembro), [m])[0]
    if primera_del_album:   # only the first photo of an album notifies
        avisos.chat_mensaje(db, settings, usuario, gid, texto, con_foto=bool(foto), mandar=request.app.state.mandar_push, mensaje_id=m.id,
                            mencionados=mencionados)
    return respuesta


def _mensaje(db: Session, gid: int, mid: int) -> ChatMensaje | None:
    m = db.get(ChatMensaje, mid)
    return m if m is not None and m.grupo_id == gid else None


@router.get("/api/grupos/{gid}/chat/foto/{mid}")
def api_foto(gid: int, mid: int, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """La foto de un mensaje, solo para miembros del grupo (404 si no, o si el mensaje o su foto se borraron)."""
    err, _ = _entrada(db, usuario, gid)
    if err is not None:
        return err
    m = _mensaje(db, gid, mid)
    clave = None if m is None or m.borrado or hidden_for(db, usuario.id).message(m) else m.foto_clave
    db.commit()   # suelta la conexión antes de la red
    datos = fotos_chat.leer(settings, gid, clave) if clave else None
    if datos is None:
        return JSONResponse({"error": "No encontrado."}, status_code=404)
    return Response(datos, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=31536000, immutable"})


@router.post("/api/grupos/{gid}/chat/leido")
def api_leido(gid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    err, _ = _entrada(db, usuario, gid)
    if err is not None:
        return err
    if str(form.get("fuera", "")).lower() in ("1", "on", "true"):   # «ya no estoy en el chat»: la siguiente push sí llega
        fila = db.scalar(select(ChatLeido).where(ChatLeido.grupo_id == gid, ChatLeido.usuario_id == usuario.id))
        if fila is not None:
            fila.visto = None
            db.commit()
        return {"fuera": True}
    try:
        pedido = int(form.get("ultimo_id", ""))
    except ValueError:
        return _err(request, "invalido", 400)
    tope = db.scalar(select(sa.func.max(ChatMensaje.id)).where(ChatMensaje.grupo_id == gid)) or 0
    fila = _leido(db, gid, usuario.id)
    fila.ultimo_id = max(fila.ultimo_id, min(pedido, tope))
    db.commit()
    return {"ultimo_id": fila.ultimo_id}


@router.post("/api/grupos/{gid}/chat/silenciar")
def api_silenciar(gid: int, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    err, miembro = _entrada(db, usuario, gid)
    if err is not None:
        return err
    miembro.chat_silenciado = str(form.get("silenciado", "")).lower() in ("1", "on", "true", "si", "sí")
    db.commit()
    return {"silenciado": miembro.chat_silenciado}


def borrar_mensaje(db: Session, m: ChatMensaje) -> None:
    """Deletes a message (and its photo object after the commit). The caller commits; also used by the moderation queue."""
    fotos_chat.pedir_borrar(db, m.grupo_id, m.foto_clave)   # se borra el objeto tras el commit
    m.foto_clave = None
    m.borrado, m.texto = True, None   # de un automático se conserva `dato` fuera de vista; la clave sigue ocupada (no vuelve a salir)
    m.cambiado = ahora()   # the `cambios` poll tells everyone else
    db.execute(sa.delete(ChatReaccion).where(ChatReaccion.mensaje_id == m.id))
    db.execute(sa.update(Grupo).where(Grupo.id == m.grupo_id, Grupo.chat_fijado == m.id).values(chat_fijado=None))


@router.post("/api/grupos/{gid}/chat/{mid}/borrar")
def api_borrar(gid: int, mid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    err, miembro = _entrada(db, usuario, gid)
    if err is not None:
        return err
    m = _mensaje(db, gid, mid)
    if m is None or m.borrado:
        return _err(request, "no_encontrado", 404)
    admin = grupos.admin_de(db.get(Grupo, gid), miembro)
    if not (admin or (m.tipo == "persona" and m.autor_id == usuario.id)):
        return _err(request, "no_puedes", 403)
    borrar_mensaje(db, m)
    db.commit()
    return {"id": m.id, "borrado": True}


@router.post("/api/grupos/{gid}/chat/{mid}/reaccion")
def api_reaccion(gid: int, mid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    err, miembro = _entrada(db, usuario, gid)
    if err is not None:
        return err
    m = _mensaje(db, gid, mid)
    if m is None or m.borrado or m.tipo != "persona" or hidden_for(db, usuario.id).message(m):
        return _err(request, "no_encontrado", 404)
    if m.autor_id == usuario.id:
        return _err(request, "propio", 400)
    emoji = str(form.get("emoji", ""))
    if emoji not in EMOJIS:
        return _err(request, "emoji", 400)
    propias = db.scalars(select(ChatReaccion).where(ChatReaccion.mensaje_id == mid, ChatReaccion.usuario_id == usuario.id)).all()
    ya = any(r.emoji == emoji for r in propias)
    for r in propias:   # one reaction per person: another emoji replaces it, the same one takes it off
        db.delete(r)
    if not ya:
        db.flush()
        db.add(ChatReaccion(mensaje_id=mid, usuario_id=usuario.id, emoji=emoji))
    m.cambiado = ahora()
    db.commit()
    return _armar(db, request, usuario, gid, grupos.admin_de(db.get(Grupo, gid), miembro), [m])[0]


def _abierto_reportado(db: Session, mid: int) -> bool:
    """True if someone has an open report on this message: a report keeps no copy of the text, so it must not change."""
    about = sa.or_(sa.and_(Reporte.tipo.in_(("chat_mensaje", "chat_foto")), Reporte.objetivo_id == mid),
                   sa.and_(Reporte.tipo == "bloqueo", Reporte.mensaje_id == mid))
    return db.scalar(select(Reporte.id).where(about, Reporte.estado == "abierto").limit(1)) is not None


@router.post("/api/grupos/{gid}/chat/{mid}/editar")
def api_editar(gid: int, mid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """The author edits the text of their own message up to 15 minutes after sending it. No push. A photo message may end with no text."""
    err, miembro = _entrada(db, usuario, gid)
    if err is not None:
        return err
    ocultos = hidden_for(db, usuario.id)
    m = _mensaje(db, gid, mid)
    if m is None or m.borrado or m.tipo != "persona" or ocultos.message(m):
        return _err(request, "no_encontrado", 404)
    if m.autor_id != usuario.id:
        return _err(request, "no_puedes", 403)
    if ahora() > m.creado + timedelta(minutes=EDITAR_MIN):
        return _err(request, "tarde", 400)
    if _abierto_reportado(db, m.id):
        return _err(request, "no_puedes", 400)
    texto = str(form.get("texto", "")).strip()
    if not texto and not m.foto_clave:
        return _err(request, "vacio", 400)
    if len(texto) > MAX_TEXTO:
        return _err(request, "largo", 400)
    if text_filter.blocked(texto):
        return _err(request, "filtro", 400)
    texto, _ = menciones.validar(db, gid, texto, excluir=ocultos.blocked)
    if (texto or None) != m.texto:
        m.texto = texto or None
        m.editado = m.cambiado = ahora()
        db.commit()
    return _armar(db, request, usuario, gid, grupos.admin_de(db.get(Grupo, gid), miembro), [m])[0]


@router.post("/api/grupos/{gid}/chat/{mid}/fijar")
def api_fijar(gid: int, mid: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db)):
    """Any member pins a message (one per group; pinning another replaces it) or takes it off (`fijar=0`)."""
    err, _ = _entrada(db, usuario, gid)
    if err is not None:
        return err
    ocultos = hidden_for(db, usuario.id)
    m = _mensaje(db, gid, mid)
    if m is None or m.borrado or m.tipo != "persona" or ocultos.message(m):
        return _err(request, "no_encontrado", 404)
    g = db.get(Grupo, gid)
    ahora_ = ahora()
    if str(form.get("fijar", "1")).lower() in ("1", "on", "true", "si", "sí"):
        if g.chat_fijado != m.id:
            anterior = db.get(ChatMensaje, g.chat_fijado) if g.chat_fijado is not None else None
            if anterior is not None:
                anterior.cambiado = ahora_
            g.chat_fijado, m.cambiado = m.id, ahora_
    elif g.chat_fijado == m.id:
        g.chat_fijado, m.cambiado = None, ahora_
    db.commit()
    return {"fijado": _fijado(db, request, usuario, gid, ocultos)}


@router.get("/api/grupos/{gid}/chat/buscar")
def api_buscar(gid: int, request: Request, q: str = "", usuario=Depends(actual), db: Session = Depends(get_db)):
    """The 50 newest messages (of the last 5,000) whose text, as people see it, contains `q` (2+ letters, no accents, no case).
    Automatic lines, deleted messages and what the viewer blocked or reported never match."""
    err, _ = _entrada(db, usuario, gid)
    if err is not None:
        return err
    buscado = _plano(q.strip())
    if len(buscado) < 2:
        return {"resultados": []}
    ocultos = hidden_for(db, usuario.id)
    filas = db.execute(select(ChatMensaje.id, ChatMensaje.texto, ChatMensaje.creado, ChatMensaje.autor_id).where(
        ChatMensaje.grupo_id == gid, ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False), ChatMensaje.texto.isnot(None))
        .order_by(ChatMensaje.id.desc()).limit(BUSCAR_VENTANA)).all()
    filas = [f for f in filas if f.id not in ocultos.chat and f.autor_id not in ocultos.people]
    noms = menciones.nombres(db, gid, set().union(*(menciones.ids_de(f.texto) for f in filas)) - ocultos.people) if filas else {}
    idioma = request.state.idioma
    aciertos = [f for f in filas if buscado in _plano(menciones.armar(f.texto, noms, idioma, usuario.id)[0] or "")][:BUSCAR_MAX]
    return {"resultados": [{"id": f.id, "creado": f.creado.isoformat()} for f in aciertos]}
