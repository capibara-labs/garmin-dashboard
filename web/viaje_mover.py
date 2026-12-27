"""Moves a route of an old zone UNDER WAY to the ordered trip that replaces the zone (docs/PLAN_VIAJES_EN_ORDEN.md, «Lo que ya existe no se pierde»).

With the switch on (the person's, or the group's own), a route of `yucatan`, `holanda` or `camino_primitivo` that is still under way does not finish
on the old map: all its km go to the first stage NOT done of the ordered trip (the backfill is delivered first), in the same version (running stays
running, walking stays walking), in one direction. The km are NOT copied or recomputed: the tramos of the old lap (the open ones and the saved ones of
the same route) are re-pointed to the new stage (`ruta`, `km_ruta`, `sentido` «ida»), so `desde`, `descuento_km`, `previo_km` and `abierto` keep
counting the same activities: a run that syncs late, a back-dated one, an edited or a deleted one counts exactly once. Then the ordered `revisar` crosses
as many stage lines as the km allow (stamp, prizes, celebration by the usual arrival path) and the rest stays in the stage that follows.

Idempotent and safe with two requests at once: the row of the trip is the gate (a person: a conditional UPDATE that only one request wins; a group: the
locked row, read again). After the move the trip is on an ordered zone, so nothing qualifies a second time. Saved tramos of the same route that would
make the stage longer than itself stay in the old zone (nothing is lost); saved km of OTHER old routes are never touched.
The ONE notice (`aviso`) is kept in `avisos_ocultos` (no migration): `mv:<who>` = «km|stamps won|stage index|zone index», `mr:<who>` = the old route;
`<who>` is «p» or «g<group id>». It is shown once and deleted. Never `async`."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from viaje import orden

from . import viaje_etapas, viaje_relleno, viajes_en_orden
from .modelos import AvisoOculto, Grupo, MiembroGrupo, Usuario, Viaje, ViajeTramo

log = logging.getLogger(__name__)
MARGEN = 0.011   # a saved tramo never fills a stage up to its line (`viaje_estado._cerrar`)


def zona_nueva(zona_vieja: str | None) -> str | None:
    """The ordered trip that replaces an old zone, or None (not an old zone, or one nothing replaces)."""
    return orden.replacement(zona_vieja) if zona_vieja in datos_viaje.PAISES else None


def _primera(zona: str, hechas) -> tuple[str, bool]:
    """(stage, repeats): the first stage not done, in order; with all done, the first one again (another lap)."""
    secuencia = orden.stage_ids(zona)
    return next(((s, False) for s in secuencia if s not in hechas), (secuencia[0], True))


def _llevar(tramos: list[ViajeTramo], nueva: str, largo: float, abiertos_repite: bool) -> None:
    """Re-points the tramos of the old lap to the stage: the open ones always, the saved ones while they fit in it (in order, as `previos` adds them)."""
    acumulado = 0.0
    for t in tramos:
        if t.cerrado:
            acumulado += max(0.0, t.km_fijo or 0.0)
            if acumulado >= largo - MARGEN:
                continue
        t.ruta, t.sentido, t.km_ruta, t.terminado = nueva, "ida", largo, False
        if not t.cerrado:
            t.lugares_km, t.auto_inicio, t.repite = None, None, True if abiertos_repite else None


def _anotar(db: Session, uids, quien: str, zona: str, km: float, vieja: str, nueva: str, ganados: int) -> None:
    """Keeps the pending notice of each person (an old one not yet shown is replaced)."""
    secuencia = orden.stage_ids(zona)
    huella = f"{km:.1f}|{ganados}|{secuencia.index(datos_viaje.ruta_base(nueva))}|{orden.TRIPS.index(zona)}"
    for uid in uids:
        for aviso_id, valor in ((f"mv:{quien}", huella), (f"mr:{quien}", datos_viaje.ruta_base(vieja)[:16])):
            fila = db.get(AvisoOculto, (uid, aviso_id))
            if fila is None:
                db.add(AvisoOculto(usuario_id=uid, aviso_id=aviso_id, huella=valor))
            else:
                fila.huella = valor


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
    base, repite = _primera(zona, set(viaje_etapas.hechas(db, usuario.id, zona)))
    nueva = base + (datos_viaje.SUFIJO_CAMINATA if datos_viaje.es_caminata(ruta_vieja) else "")
    largo = viaje_etapas.largo_nuevo(zona, nueva)
    km = viaje_estado.km_actual(db, usuario, viaje)
    gano = db.execute(sa.update(Viaje).where(Viaje.id == viaje.id, Viaje.pais == vieja, Viaje.ruta == ruta_vieja)
                      .values(pais=zona, ruta=nueva, sentido="ida", abandonado=False, version_siguiente=None)).rowcount
    if not gano:   # another request moved it first
        db.rollback()
        return None
    lap = [t for t in tramos if t.ruta == ruta_vieja and viaje_estado.sentido_de(t) == viaje_estado.sentido_de(abierto)]
    _llevar(lap, nueva, largo, repite)
    db.commit()
    db.refresh(viaje)
    llegada = viaje_etapas.revisar(db, usuario, viaje, hoy, fecha_minima=hoy)
    _anotar(db, [usuario.id], "p", zona, km, ruta_vieja, nueva, len(llegada["etapas"]) if llegada else 0)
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
    hechas = viaje_etapas_grupo.terminadas(d.tramos, zona)
    base, repite = _primera(zona, hechas)
    nueva = base + (datos_viaje.SUFIJO_CAMINATA if datos_viaje.es_caminata(ruta_vieja) else "")
    largo = viaje_etapas_grupo._largo(zona, d.tramos, nueva)
    km = sum(d.km_vivo(t) for t in lap)
    _llevar(lap, nueva, largo, repite)
    bloq.pais, bloq.ruta, bloq.sentido, bloq.abandonado, bloq.version_siguiente = zona, nueva, "ida", False, None
    db.flush()
    d.tramos = d.leer_tramos(db, bloq)
    llegada = viaje_etapas_grupo.revisar(db, bloq, d, hoy)
    uids = [u for u in db.scalars(sa.select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == bloq.grupo_id))]
    _anotar(db, uids, f"g{bloq.grupo_id}", zona, km, ruta_vieja, nueva, len(llegada["etapas"]) if llegada else 0)
    db.commit()
    return llegada


# ---- The notice ----
def pendientes(db: Session, uid: int, quien: str) -> dict[str, tuple[str, str]]:
    """{zone: (the «km|stamps|stage|zone» note, the old route)} of what was moved for `quien` and not told yet. One query."""
    filas = {f.aviso_id: f.huella for f in db.scalars(sa.select(AvisoOculto).where(AvisoOculto.usuario_id == uid,
                                                                                    AvisoOculto.aviso_id.in_((f"mv:{quien}", f"mr:{quien}"))))}
    if f"mv:{quien}" not in filas:
        return {}
    km, ganados, etapa, zona = filas[f"mv:{quien}"].split("|")
    return {orden.TRIPS[int(zona)]: (f"{km}|{ganados}|{etapa}", filas.get(f"mr:{quien}", ""))}


def aviso(db: Session, uid: int, quien: str, zona: str, idioma: str, unidad: str | None, hecho: dict | None = None) -> dict | None:
    """The ONE notice of a move ({titulo, texto}) for the trip `zona`, or None. Shown once: the note is deleted (commits). `hecho` = `pendientes`
    already read. A stamp won in the move is told in the same sentence, so the celebration never contradicts it."""
    pend = (hecho if hecho is not None else pendientes(db, uid, quien)).get(zona)
    if pend is None:
        return None
    km, ganados, indice = pend[0].split("|")
    etapa = orden.load(zona)["stages"][int(indice)]
    nombre = lambda t: t["name_en"] if idioma == "en" else t["name"]   # noqa: E731
    base = pend[1]
    vieja = next((r for r in datos_viaje.cargar(orden.replaced(zona), idioma)["rutas"] if r["id"] == base), None)
    lugar_viejo = vieja["nombre"] if vieja else orden.load(zona)["name"]["en" if idioma == "en" else "es"]
    clave = ("viaje.movido_x" if quien == "p" else "viaje.movido_g") + ("_sellos" if int(ganados) else "")
    with i18n.usar_unidad(unidad):
        texto = i18n.t(clave, idioma, viejo=lugar_viejo, viaje=orden.load(zona)["name"]["en" if idioma == "en" else "es"], km=f"{float(km):g}",
                       lugar=nombre(etapa["towns"][-1]), n=int(ganados))
    db.execute(sa.delete(AvisoOculto).where(AvisoOculto.usuario_id == uid, AvisoOculto.aviso_id.in_((f"mv:{quien}", f"mr:{quien}"))))
    db.commit()
    return {"titulo": i18n.t("viaje.movido_t", idioma), "texto": texto}


def juntar(movido: dict | None, relleno: dict | None) -> dict | None:
    """One box when both notices apply: the move first, then what the backfill delivered."""
    if movido is None or relleno is None:
        return movido or relleno
    return {"titulo": movido["titulo"], "texto": f"{movido['texto']} {relleno['texto']}"}
