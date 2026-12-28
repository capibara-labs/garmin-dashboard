"""Moves a route of an old zone UNDER WAY to the ordered trip that replaces the zone (docs/PLAN_VIAJES_EN_ORDEN.md, «Lo que ya existe no se pierde»).

With the switch on (the person's, or the group's own), a route of `yucatan`, `holanda` or `camino_primitivo` that is still under way does not finish
on the old map: all its km go to the first stage NOT done of the ordered trip (the backfill is delivered first), in the same version (running stays
running, walking stays walking), in one direction. The km are NOT copied or recomputed: the tramos of the old lap (the open ones and the saved ones of
the same route) are re-pointed to the new stage (`ruta`, `km_ruta`, `sentido` «ida»), so `desde`, `descuento_km`, `previo_km` and `abierto` keep
counting the same activities: a run that syncs late, a back-dated one, an edited or a deleted one counts exactly once. The SAVED tramos of the lap
(earlier attempts; a group's paused, left or deleted-account members) are poured in order into the stages under the same owner, completing the ones they
fill (`_llevar`). Then the ordered `revisar` crosses as many stage lines as the live km allow (stamp, prizes, celebration by the usual arrival path) and
the rest stays in the stage that follows. No km is left behind: see `tests/test_mover_en_curso_invariante.py`.

Idempotent and safe with two requests at once: the row of the trip is the gate (a person: a conditional UPDATE that only one request wins; a group: the
locked row, read again). After the move the trip is on an ordered zone, so nothing qualifies a second time. Saved km of OTHER old routes (not the one
under way) are never touched.
The ONE notice (`aviso`) is kept in `avisos_ocultos` (no migration): `mv:<who>` = «km|stamps won|stage index|zone index», `mr:<who>` = the old route,
`md:<who>` = the local day it was first told; `<who>` is «p» or «g<group id>». It is told, with the same words, until the end of that day and deleted by the
first read of another day. Never `async`."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from viaje import orden

from . import viaje_etapas, viaje_largo, viaje_lugares, viaje_relleno, viajes_en_orden
from .modelos import AvisoOculto, Grupo, MiembroGrupo, Sello, Usuario, Viaje, ViajeTramo

log = logging.getLogger(__name__)
MARGEN = 0.011   # a saved tramo never fills a stage up to its line (`viaje_estado._cerrar`)


def zona_nueva(zona_vieja: str | None) -> str | None:
    """The ordered trip that replaces an old zone, or None (not an old zone, or one nothing replaces)."""
    return orden.replacement(zona_vieja) if zona_vieja in datos_viaje.PAISES else None


def _primera(zona: str, hechas) -> tuple[str, bool]:
    """(stage, repeats): the first stage not done, in order; with all done, the first one again (another lap)."""
    secuencia = orden.stage_ids(zona)
    return next(((s, False) for s in secuencia if s not in hechas), (secuencia[0], True))


def _copia(t: ViajeTramo, **cambios) -> ViajeTramo:
    """A new row with the fields of `t` (the id and the stage are what change): used to split a saved tramo over several stages."""
    campos = {c.key: getattr(t, c.key) for c in sa.inspect(ViajeTramo).column_attrs if c.key != "id"}
    return ViajeTramo(**{**campos, **cambios})


def _llevar(db: Session, tramos: list[ViajeTramo], zona: str, hechas, caminando: bool, grupo: bool, hoy: date, sello, repite_primera: bool
            ) -> tuple[str, float, bool, int]:
    """Re-points the whole lap (`tramos`, in id order) to the ordered trip. The OPEN tramos keep counting live; the SAVED ones (km_fijo: a paused or
    left member, an earlier attempt, a deleted account) are poured in order into the stages, each member's km under the same owner: a stage that
    fills up is completed (`sello(uid -> km in the stage)` gives its stamp; a group's pieces are `terminado`) and the rest goes on in the next stage
    not done, like live km do. A saved tramo is split in two rows when it crosses a stage line. What is left in the last stage stays saved there and
    the open tramos continue on top of it. Returns (route under way, its length, repeats, stages completed). Adds rows: the open tramos are
    re-created after them so the last tramo of the trip is still an open one (the chain of the next stage reads it)."""
    hechas = set(hechas)
    sufijo = datos_viaje.SUFIJO_CAMINATA if caminando else ""

    def abrir() -> tuple[str, float, bool]:
        base, repite = _primera(zona, hechas)
        return base + sufijo, viaje_etapas.largo_nuevo(zona, base + sufijo, solo=not grupo), repite
    ruta, largo, repite = abrir()
    usado, por_usuario, piezas, completadas, nuevas = 0.0, {}, [], 0, False
    for t in (x for x in tramos if x.cerrado):
        resto, primera = max(0.0, t.km_fijo or 0.0), True
        while primera or resto > 1e-9:
            room = largo - usado
            completa = resto > 1e-9 and resto >= room - MARGEN
            parte = room if completa else resto
            destino = t if primera else _copia(t)
            if not primera:
                db.add(destino)
                nuevas = True
            destino.ruta, destino.sentido, destino.km_ruta, destino.km_fijo = ruta, "ida", largo, round(parte, 3)
            destino.descuento_km, destino.lugares_km, destino.terminado, destino.repite = 0.0, None, False, None
            piezas.append(destino)
            por_usuario[destino.usuario_id] = por_usuario.get(destino.usuario_id, 0.0) + parte
            usado += parte
            resto -= parte
            primera = False
            if completa:
                for x in piezas:
                    x.terminado = grupo
                sello(ruta, por_usuario)
                hechas.add(datos_viaje.ruta_base(ruta))
                completadas += 1
                usado, por_usuario, piezas = 0.0, {}, []
                ruta, largo, repite = abrir()
            if completadas > viaje_etapas.SALIDA_MAX:
                break
    for t in (x for x in tramos if not x.cerrado):
        destino = _copia(t) if nuevas else t
        if nuevas:
            db.add(destino)
            db.delete(t)
        destino.ruta, destino.sentido, destino.km_ruta, destino.lugares_km = ruta, "ida", largo, None
        destino.auto_inicio, destino.repite = None, True if repite else None
    return ruta, largo, repite, completadas


def _anotar(db: Session, uids, quien: str, zona: str, km: float, vieja: str, nueva: str, ganados: int) -> None:
    """Keeps the pending notice of each person (an old one is replaced and told again from the start)."""
    secuencia = orden.stage_ids(zona)
    huella = f"{km:.1f}|{ganados}|{secuencia.index(datos_viaje.ruta_base(nueva))}|{orden.TRIPS.index(zona)}"
    for uid in uids:
        db.execute(sa.delete(AvisoOculto).where(AvisoOculto.usuario_id == uid, AvisoOculto.aviso_id == f"md:{quien}"))
        for aviso_id, valor in ((f"mv:{quien}", huella), (f"mr:{quien}", datos_viaje.ruta_base(vieja)[:16])):
            fila = db.get(AvisoOculto, (uid, aviso_id))
            if fila is None:
                db.add(AvisoOculto(usuario_id=uid, aviso_id=aviso_id, huella=valor))
            else:
                fila.huella = valor


def _vuelta_en_curso(vieja: str, tramos: list[ViajeTramo]) -> list[ViajeTramo]:
    """The tramos of the lap UNDER WAY of a person's route (`tramos`: all of that route and direction, in order): the saved ones up to the last time
    the goal was reached belong to a lap already finished (its stamp was delivered by the backfill), so their km do not come back."""
    cerrados = [t for t in tramos if t.cerrado]
    inicio = 0
    for i, t in enumerate(cerrados):
        if (t.km_fijo or 0.0) > 0 and viaje_largo.previos(vieja, cerrados[inicio:i + 1], False) == 0:
            inicio = i + 1
    return cerrados[inicio:] + [t for t in tramos if not t.cerrado]


# ---- A person ----
def persona(db: Session, usuario: Usuario, viaje: Viaje | None, hoy: date) -> dict | None:
    """The person's route under way in an old zone goes to the ordered trip (switch on). Returns what the ordered `revisar` returns (the arrivals the
    km crossed) or None. Without the switch, without a route under way or outside an old zone it does nothing and asks the database nothing."""
    if viaje is None or viaje.ruta is None or not viajes_en_orden.persona_lo_tiene(usuario) or zona_nueva(viaje.pais) is None:
        return None
    from . import viaje_estado   # lazy: viaje_estado calls this
    vieja, ruta_vieja = viaje.pais, viaje.ruta
    zona = zona_nueva(vieja)
    if viaje_relleno.entregar(db, usuario.id, zona):
        db.commit()
        viaje_relleno.premiar(db, usuario.id, hoy)
    tramos = viaje_estado._tramos(db, viaje)
    abierto = tramos[-1] if tramos and not tramos[-1].cerrado and tramos[-1].ruta == ruta_vieja else None
    if abierto is None:
        return None
    caminando = datos_viaje.es_caminata(ruta_vieja)
    lap = _vuelta_en_curso(vieja, [t for t in tramos if t.ruta == ruta_vieja and viaje_estado.sentido_de(t) == viaje_estado.sentido_de(abierto)])
    km = sum(max(0.0, t.km_fijo or 0.0) for t in lap if t.cerrado) + viaje_estado._km_del_tramo(db, usuario, abierto)   # all of the lap
    gano = db.execute(sa.update(Viaje).where(Viaje.id == viaje.id, Viaje.pais == vieja, Viaje.ruta == ruta_vieja)
                      .values(pais=zona, abandonado=False, version_siguiente=None)).rowcount
    if not gano:   # another request moved it first
        db.rollback()
        return None
    db.refresh(viaje)
    hechas = set(viaje_etapas.hechas(db, usuario.id, zona))
    primera = _primera(zona, hechas)[0]   # where the km go first: the stamp the notice names
    ruta, _, _, completadas = _llevar(
        db, lap, zona, hechas, caminando, False, hoy,
        lambda r, por: viaje_lugares.sumar_sello(db, usuario.id, zona, r, "p", hoy, "ida"), False)
    viaje.ruta, viaje.sentido = ruta, "ida"
    db.commit()
    llegada = viaje_etapas.revisar(db, usuario, viaje, hoy, fecha_minima=hoy, postal=False)   # old km: no postcard is announced
    _anotar(db, [usuario.id], "p", zona, km, ruta_vieja, primera, completadas + (len(llegada["etapas"]) if llegada else 0))
    db.commit()
    return llegada


# ---- A group ----
def grupo(db: Session, viaje: Viaje, d, hoy: date | None) -> dict | None:
    """The group's route under way in an old zone goes to the ordered trip (only when THE GROUP's switch is on). `d` (`viaje_grupo._Datos`) is
    refreshed. Returns what the ordered group `revisar` returns, or None."""
    if viaje.ruta is None or zona_nueva(viaje.pais) is None:
        return None
    from . import viaje_etapas_grupo, viaje_grupo as vg
    if not viaje_etapas_grupo.tiene(db.get(Grupo, viaje.grupo_id)):
        return None
    db.flush()
    bloq = vg.viaje_de(db, viaje.grupo_id, bloquear=True)   # the row is locked: a second request reads it already moved
    if bloq is None or bloq.ruta is None or zona_nueva(bloq.pais) is None:
        return None
    d.tramos = d.leer_tramos(db, bloq)
    vieja, ruta_vieja, sentido = bloq.pais, bloq.ruta, vg.sentido_de(bloq)
    zona = zona_nueva(vieja)
    lap = vg._de_la_ruta(d.tramos, ruta_vieja, sentido)
    if not lap:
        return None
    caminando = datos_viaje.es_caminata(ruta_vieja)
    km = sum((max(0.0, t.km_fijo or 0.0) if t.cerrado else d.km_vivo(t)) for t in lap)   # all of the lap
    bloq.pais, bloq.abandonado, bloq.version_siguiente = zona, False, None
    gid = bloq.grupo_id
    miembros = vg._miembros_desde(db, gid)
    nombre = db.get(Grupo, gid).nombre
    fecha = hoy or bloq.desde
    for u in db.scalars(sa.select(Usuario).where(Usuario.id.in_(miembros)).order_by(Usuario.id)).all():
        if viajes_en_orden.persona_lo_tiene(u):   # their old stamps first: a stamp of the move adds to them, whoever opens the app first
            viaje_relleno.entregar(db, u.id, zona)

    def sello(r: str, por: dict) -> None:   # who has at least one km in the stage and is in the group now (paused too), as today's rule
        for u, kms in por.items():
            if u is not None and kms > 0 and u in miembros:
                viaje_lugares.sumar_sello(db, u, zona, r, f"g{gid}", fecha, "ida", nombre=nombre)
        bloq.llegada = fecha
    hechas = viaje_etapas_grupo.terminadas(d.tramos, zona)
    primera = _primera(zona, hechas)[0]
    ruta, _, _, completadas = _llevar(db, lap, zona, hechas, caminando, True, fecha, sello, False)
    bloq.ruta, bloq.sentido = ruta, "ida"
    db.flush()
    d.tramos = d.leer_tramos(db, bloq)
    llegada = viaje_etapas_grupo.revisar(db, bloq, d, hoy, en_chat=False, postal=False)   # old km: the notice tells it, the chat does not say it again
    vg._lugares(db, bloq, d, postal=False)   # the towns the moved km already passed are noted now, without a postcard notice
    uids = [u for u in db.scalars(sa.select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == gid))]
    _anotar(db, uids, f"g{gid}", zona, km, ruta_vieja, primera, completadas + (len(llegada["etapas"]) if llegada else 0))
    db.commit()
    return llegada


# ---- The notice ----
def _ids(quien: str) -> tuple:
    return (f"mv:{quien}", f"mr:{quien}", f"md:{quien}")


def pendientes(db: Session, uid: int, quien: str, hoy: date) -> dict[str, tuple[str, str]]:
    """{zone: (the «km|stamps|stage» note, the old route)} of what was moved for `quien` and may still be told TODAY (`hoy`, the person's local day).
    The notice lives from the first time it is told until the end of that day: it can be told again the same day (the screen asks from two places) and
    never on another. The first read of another day deletes it, and marks the backfill's stamps of that zone as told so their box never comes alone
    afterwards. One query (plus the delete on the day after)."""
    filas = {f.aviso_id: f.huella for f in db.scalars(sa.select(AvisoOculto).where(AvisoOculto.usuario_id == uid, AvisoOculto.aviso_id.in_(_ids(quien))))}
    if f"mv:{quien}" not in filas:
        return {}
    km, ganados, etapa, zona = filas[f"mv:{quien}"].split("|")
    if f"md:{quien}" in filas and filas[f"md:{quien}"] != hoy.isoformat():
        db.execute(sa.delete(AvisoOculto).where(AvisoOculto.usuario_id == uid, AvisoOculto.aviso_id.in_(_ids(quien))))
        db.execute(sa.update(Sello).where(Sello.usuario_id == uid, Sello.pais == orden.TRIPS[int(zona)], Sello.relleno.is_(True)).values(relleno=False))
        db.commit()
        return {}
    return {orden.TRIPS[int(zona)]: (f"{km}|{ganados}|{etapa}", filas.get(f"mr:{quien}", ""))}


def aviso(db: Session, uid: int, quien: str, zona: str, idioma: str, unidad: str | None, hecho: dict | None = None, hoy: date | None = None) -> dict | None:
    """The ONE notice of a move ({titulo, texto}) for the trip `zona`, or None. The first time it is told it is stamped with `hoy` (`md:`), and it
    comes again, with the same words, all that day. Two requests at once stamp it once (the second insert is ignored). `hecho` = `pendientes` already
    read. A stamp won in the move is told in the same sentence, so the celebration never contradicts it."""
    pend = (hecho if hecho is not None else pendientes(db, uid, quien, hoy)).get(zona)
    if pend is None:
        return None
    km, ganados, indice = pend[0].split("|")
    etapa = orden.load(zona)["stages"][int(indice)]
    nombre = lambda t: t["name_en"] if idioma == "en" else t["name"]   # noqa: E731
    base = pend[1]
    vieja = next((r for r in datos_viaje.cargar(orden.replaced(zona), idioma)["rutas"] if r["id"] == base), None)
    lugar_viejo = vieja["nombre"] if vieja else orden.load(zona)["name"]["en" if idioma == "en" else "es"]
    clave = ("viaje.movido_x" if quien == "p" else "viaje.movido_g") + ("_varios" if int(ganados) > 1 else "_sellos" if int(ganados) else "")
    with i18n.usar_unidad(unidad):
        texto = i18n.t(clave, idioma, viejo=lugar_viejo, viaje=orden.load(zona)["name"]["en" if idioma == "en" else "es"], km=f"{float(km):g}",
                       lugar=nombre(etapa["towns"][-1]), n=int(ganados))
    if db.get(AvisoOculto, (uid, f"md:{quien}")) is None:
        try:
            with db.begin_nested():
                db.add(AvisoOculto(usuario_id=uid, aviso_id=f"md:{quien}", huella=(hoy or date.today()).isoformat()))
            db.commit()
        except IntegrityError:   # another request stamped it first
            db.rollback()
    return {"titulo": i18n.t("viaje.movido_t", idioma), "texto": texto}


def juntar(movido: dict | None, relleno: dict | None) -> dict | None:
    """One box when both notices apply: the move first, then what the backfill delivered."""
    if movido is None or relleno is None:
        return movido or relleno
    return {"titulo": movido["titulo"], "texto": f"{movido['texto']} {relleno['texto']}"}
