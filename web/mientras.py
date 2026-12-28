"""`ui.mientras`: the «Mientras no estabas» card of Hoy. What the person earned AFTER their previous visit and that is older than the festejo
window (`premios.DIAS_AUSENTE`: the newer ones play by themselves) would never be told otherwise: arrivals, stamps and prizes, and the big things of the
trainings (`celebraciones.pasadas`: races, the plan finished, the records that still stand; never sessions nor full weeks). Python decides the rows (plain text, newest
first, `MAXIMO` rows and «y N más»); the site paints them and «Ocultar» (`/avisos/ocultar`, fingerprint = the listed things) hides them.
The previous visit is the latest day before today with an `abrir` count in `uso_diario`: the next day's visit moves it forward, so the same
things never show twice. No visit on record: no card. Never breaks the data.json.
A person away `DIAS_TODO` days or more gets ONE card with everything since the previous visit, up to today (arrivals, prizes, the big things of the trainings,
the postcards that came, what the groups advanced) and `todo: True`: the site then plays none of those celebrations (it marks them seen) and `ui.postales`
loses the unopened cards the card already told. Under that, the old rules stand (the festejos play by themselves, the card only tells the older things)."""
import hashlib
import logging
from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from viaje import orden
from dashboard import i18n
from dashboard import viaje as v

from . import premios, viaje_km, viajes_en_orden
from .modelos import Grupo, MiembroGrupo, Premio, Sello, UsoDiario, Viaje, ViajeTramo

log = logging.getLogger("ahi.mientras")

MAXIMO = 5
MAXIMO_TODO = 8   # the one card of a long absence holds more rows
DIAS_TODO = 3   # away this many days (or more): one card with everything, no stacked celebrations
HREF = "#viaje/mio/pasaporte"
HREF_ENTRENO = "#progreso"   # with nothing of a trip on the card: the records live there
ID_AVISO = "mientras"
DIAS_LINEA = 3   # the groups' advance is told only to who was away this many days (or more)
ATRAS_MAX = 60   # never reach further back than this many days, whatever the last visit says


def visita_anterior(db: Session, uid: int, hoy: date) -> date | None:
    """The latest day before `hoy` the person opened the app (None: no record)."""
    return db.scalar(sa.select(sa.func.max(UsoDiario.dia)).where(UsoDiario.usuario_id == uid, UsoDiario.evento == "abrir", UsoDiario.dia < hoy))


def cuando(fecha: date, idioma: str) -> str:
    """«vie 19 mar» / «Fri Mar 19»."""
    dias, meses = i18n.t("motor.dias_cortos", idioma).split(","), i18n.t("motor.meses_cortos", idioma).split(",")
    return i18n.t("mientras.cuando", idioma, dia=dias[fecha.weekday()], d=fecha.day, mes=meses[fecha.month - 1])


def _nombre_ruta(pais: str, ruta: str, grupo: bool, idioma: str) -> str | None:
    r = datos_viaje.ruta_de(pais, ruta, grupo=grupo, idioma=idioma) or datos_viaje.ruta_de(pais, ruta, grupo=not grupo, idioma=idioma)
    return r["nombre"] if r else None


def _filas(db: Session, uid: int, desde: date, hasta: date, idioma: str) -> list[tuple[date, int, str]]:
    """[(day, order, text)] of everything earned with `desde` <= day <= `hasta`: arrivals, stamps won in passing, prizes."""
    out: list[tuple[date, int, str]] = []
    dia = sa.func.coalesce(Sello.ultima, Sello.fecha)
    ocultas = viajes_en_orden.zonas_ocultas(db, uid)
    sellos = db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, dia >= desde, dia <= hasta, Sello.pais.notin_(ocultas), Sello.relleno.is_(None))).all()   # a backfilled stamp has its own notice   # an ordered trip only for who has the switch on
    mudos = premios.viajes_sin_km(db, uid) if any(s.clave != "p" for s in sellos) else set()
    for s in sellos:
        grupo = s.clave != "p"
        if grupo and (int(s.clave[1:]), datos_viaje.ruta_base(s.ruta)) in mudos:
            continue   # a member who put in 0 km does not celebrate that trip
        nombre = _nombre_ruta(s.pais, s.ruta, grupo, idioma)
        if nombre is not None and s.pais in orden.TRIPS:   # a stage is told by the town it reaches: «Llegaste a Ensenada», not «a Tijuana a Ensenada»
            nombre = datos_viaje.ruta_de(s.pais, s.ruta, idioma=idioma)["paradas"][-1]["nombre"]
        if nombre is None:
            continue
        d = s.ultima or s.fecha
        cuando_ = cuando(d, idioma)
        if s.de_paso:
            out.append((d, 1, i18n.t("mientras.sello_nuevo", idioma, ruta=nombre, cuando=cuando_)))
        elif grupo:
            out.append((d, 0, i18n.t("mientras.grupo_llego", idioma, grupo=s.grupo_nombre or "", ruta=nombre, cuando=cuando_).replace("  ", " ").strip()))
        else:
            out.append((d, 0, i18n.t("mientras.llegaste", idioma, ruta=nombre, cuando=cuando_)))
    filas = db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.fecha >= desde, Premio.fecha <= hasta)).all()
    marca = next((p.fecha for p in db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.zona == premios.MARCA_ZONA,
                                                                        Premio.clave == premios.MARCA_CLAVE))), None)
    callados = premios.silenciados(db, uid)[0] if filas else set()
    for p in filas:
        if p.zona not in premios.zonas() or p.zona in ocultas or p.clave not in premios.CLAVES_TODAS or p.fecha == marca or (p.zona, p.clave) in callados:
            continue
        titulo = premios.textos(p.zona, p.clave, p.eleccion is not None, idioma)[0]
        nombre = titulo.strip("¡!")   # the festejo title is an exclamation; a row is plain text
        clave = "mientras.premio" if nombre.lower().startswith(("ganaste", "you won", "you earned")) else "mientras.ganaste"   # never «Ganaste: Ganaste…»
        out.append((p.fecha, 2, i18n.t(clave, idioma, nombre=nombre, cuando=cuando(p.fecha, idioma))))
    return out


def _reloj(seg: int) -> str:
    return f"{seg // 3600}:{seg % 3600 // 60:02d}:{seg % 60:02d}" if seg >= 3600 else f"{seg // 60}:{seg % 60:02d}"


BIG_THINGS = ("plan", "carrera", "record", "larga")   # the kinds of `celebraciones.hoy` a long-absence card also tells (never sessions nor full weeks)


def _de_entreno(pasadas: list, desde: date, idioma: str, unidad: str, hasta: date | None = None) -> list[tuple[date, int, str]]:
    """The rows of `celebraciones.pasadas` earned from `desde` on (Python already left out what still plays by itself). With a long absence `pasadas`
    also carries the big things of `celebraciones.hoy` (a record there has its own translated `nombre` and no `marca`)."""
    out = []
    with i18n.usar_unidad(unidad):
        for x in pasadas:
            d = date.fromisoformat(x["fecha"])
            if d < desde or (hasta is not None and d > hasta):
                continue
            cuando_ = cuando(d, idioma)
            if x["tipo"] == "plan":
                out.append((d, -4, i18n.t("mientras.plan", idioma, cuando=cuando_)))
            elif x["tipo"] == "carrera":
                out.append((d, -3, i18n.t("mientras.carrera", idioma, km=f"{round(x['km'], 1):g}", tiempo=_reloj(round(x["tiempo_s"])), cuando=cuando_)))
            elif x["tipo"] == "record":
                marca = i18n.t(f"motor.marca.{x['marca']}", idioma) if x.get("marca") else x["nombre"]
                out.append((d, -2, i18n.t("mientras.record", idioma, marca=marca, tiempo=_reloj(x["ahora_s"]), cuando=cuando_)))
            elif x["tipo"] == "larga":
                out.append((d, -1, i18n.t(f"mientras.larga_{x['clase']}", idioma, km=f"{x['km']:g}", cuando=cuando_)))
    return out


def _avance_de_grupo(db: Session, uid: int, anterior: date, hoy: date, idioma: str, unidad: str) -> tuple[int, str, str] | None:
    """(group id, «Los Pech avanzó 23 km», link text) of the group of the person that advanced most since the previous visit, counting only the km of the
    OTHER members who share (an open tramo of the trip in progress) from the day after that visit. None: no group, under `DIAS_LINEA` days, or 0 km.
    Four queries at most (groups with their tramos, then the activities of the others); none when the person has no group trip in progress."""
    if (hoy - anterior).days < DIAS_LINEA:
        return None
    tramos = db.execute(sa.select(Grupo.id, Grupo.nombre, ViajeTramo.usuario_id, ViajeTramo.desde, ViajeTramo.previo_km, MiembroGrupo.unido)
                        .join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id).join(Viaje, Viaje.grupo_id == Grupo.id)
                        .join(ViajeTramo, ViajeTramo.viaje_id == Viaje.id)
                        .where(MiembroGrupo.usuario_id == uid, Viaje.ruta.is_not(None), ViajeTramo.cerrado.is_(False),
                               ViajeTramo.usuario_id.is_not(None), ViajeTramo.usuario_id != uid)).all()
    if not tramos:
        return None
    desde = anterior + timedelta(days=1)
    acts = viaje_km.de_personas(db, {t[2] for t in tramos}, desde)
    km: dict[int, float] = {}
    nombres: dict[int, str] = {}
    for gid, nombre, otra, abierto, previo, unido in tramos:
        nombres[gid] = nombre
        inicio = max(desde, abierto, unido.date())   # never km from before the person joined the group
        km[gid] = km.get(gid, 0.0) + sum(k for f, k in v.sin_previo(acts.get(otra, []), abierto, previo) if inicio <= f <= hoy)
    gid = max(km, key=lambda g: (km[g], -g))
    if km[gid] < 0.5:   # «0 km» would round to nothing
        return None
    with i18n.usar_unidad(unidad):
        return gid, i18n.t("mientras.grupo_avanzo", idioma, grupo=nombres[gid], km=str(round(km[gid]))), i18n.t("mientras.ver_viaje", idioma)


def postales_sin_abrir(cartas: list) -> list[dict]:
    """The postcards of `ui.postales` nobody opened yet."""
    return [c for c in cartas or [] if not c.get("abierta")]


def _fila_postales(cartas: list, idioma: str) -> str | None:
    """One row about the postcards that came: «Te llegó una postal: Mérida», «Te llegaron 2 postales: Mérida y Uxmal» or «Te llegaron 4 postales:
    Mérida, Uxmal y 2 más» (the first two named)."""
    if not cartas:
        return None
    lugares = [c.get("lugar") or "" for c in cartas]
    if len(cartas) == 1:
        return i18n.t("mientras.postal_una", idioma, lugar=lugares[0])
    if not all(lugares[:2]):
        return i18n.t("mientras.postales_sin_lugar", idioma, n=len(cartas))
    if len(cartas) == 2:
        return i18n.t("mientras.postales_dos", idioma, a=lugares[0], b=lugares[1])
    return i18n.t("mientras.postales_n", idioma, n=len(cartas), a=lugares[0], b=lugares[1], mas=len(cartas) - 2)


def _de_larga_ausencia(db: Session, uid: int, anterior: date, hoy: date, idioma: str, unidad: str, pasadas: list, recientes: list,
                       cartas: list) -> dict | None:
    """The one card of an absence of `DIAS_TODO` days or more: everything since the previous visit up to YESTERDAY, each thing once. What happens today
    (an arrival, a prize, a record) is not on it: the site plays it as always (`hoy` tells it which day is today). None: nothing to tell."""
    desde = max(anterior + timedelta(days=1), hoy - timedelta(days=ATRAS_MAX))
    ayer = hoy - timedelta(days=1)
    del_viaje = _filas(db, uid, desde, ayer, idioma)
    de_entreno = _de_entreno([*pasadas, *(x for x in recientes if x.get("tipo") in BIG_THINGS)], desde, idioma, unidad, ayer)
    logros = sorted([*del_viaje, *de_entreno], key=lambda x: (x[0], -x[1]), reverse=True)
    avance = _avance_de_grupo(db, uid, anterior, hoy, idioma, unidad)
    extras = [t for t in (_fila_postales(cartas, idioma), avance and avance[1]) if t]   # told last, and never cut by the cap
    if not logros and not extras:
        return None
    sitio = MAXIMO_TODO - len(extras)
    textos = [t for _, _, t in logros]
    corte = len(textos) - sitio
    fija = [f"g{avance[0]}|{anterior.isoformat()}"] if avance else []   # the group's km growing never brings a hidden card back
    huella = hashlib.sha1("|".join([*textos, *extras[:len(extras) - len(fija)], *fija]).encode()).hexdigest()[:16]
    tarjeta = {"titulo": i18n.t("mientras.titulo", idioma), "filas": [*textos[:sitio], *extras],
               "mas": i18n.t("viaje.novedades_mas", idioma, n=corte) if corte > 0 else None, "todo": True, "hoy": hoy.isoformat(), "huella": huella}
    if del_viaje:
        return {**tarjeta, "href": HREF}
    if de_entreno:
        return {**tarjeta, "href": HREF_ENTRENO, "enlace": i18n.t("mientras.ver_progreso", idioma)}
    if avance:
        return {**tarjeta, "href": f"#juntos/{avance[0]}/viaje", "enlace": avance[2]}
    return {**tarjeta, "href": HREF}   # only postcards: the passport (the site's default link)


def de(db: Session, uid: int, hoy: date, idioma: str, unidad: str = "km", pasadas: list = (), recientes: list = (), cartas: list = ()) -> dict | None:
    """{titulo, filas: [text, up to MAXIMO], mas: «y 3 más» | None, href, huella} or None. `huella` = what the rows are made of (the fingerprint
    for «Ocultar»; it never reaches the site as such: `calculo` puts it in `ui.avisos`). `pasadas`: the big things of the trainings, already computed;
    `recientes`: `celebraciones.hoy` and `cartas`: the unopened postcards of `ui.postales`, both only for a long absence (`DIAS_TODO`)."""
    try:
        anterior = visita_anterior(db, uid, hoy)
        if anterior is None:
            return None
        if (hoy - anterior).days >= DIAS_TODO:
            return _de_larga_ausencia(db, uid, anterior, hoy, idioma, unidad, list(pasadas), list(recientes), list(cartas))
        desde = max(anterior + timedelta(days=1), hoy - timedelta(days=ATRAS_MAX))
        hasta = hoy - timedelta(days=premios.DIAS_AUSENTE + 1)   # newer than this plays by itself
        del_viaje = _filas(db, uid, desde, hasta, idioma) if desde <= hasta else []   # somebody who comes daily asks nothing
        todas = sorted([*del_viaje, *_de_entreno(pasadas, desde, idioma, unidad)], key=lambda x: (x[0], -x[1]), reverse=True)
        if not todas:
            return None
        textos = [t for _, _, t in todas]
        extra = len(textos) - MAXIMO
        huella = hashlib.sha1("|".join(textos).encode()).hexdigest()[:16]
        return {"titulo": i18n.t("mientras.titulo", idioma), "filas": textos[:MAXIMO],
                "mas": i18n.t("viaje.novedades_mas", idioma, n=extra) if extra > 0 else None,
                **({"href": HREF} if del_viaje else {"href": HREF_ENTRENO, "enlace": i18n.t("mientras.ver_progreso", idioma)}), "huella": huella}
    except Exception:   # noqa: BLE001 - Hoy works without this card
        log.exception("ui.mientras de usuario %s", uid)
        db.rollback()
        return None
