"""Backfill of an ordered trip that takes the place of an old zone (docs/PLAN_VIAJES_EN_ORDEN.md, C1: the Camino).

Who already has the stamp of a place in the old zone receives everything of the stage that arrives at that place in the ordered trip: its stamp (same
origin, date and version) and the stickers of its towns, each with the day the person got there. Only data that already exists is copied, so nothing is
invented; a stage the person already has (in any version) is skipped. It is idempotent by its own data: running it twice, or turning the switch off and
on, delivers nothing twice and takes nothing away. The delivered stamps carry `Sello.relleno` = True until their ONE notice is shown (`aviso`).
Never `async`; the callers only run it for a person with the switch on."""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from viaje import orden

from . import lecturas
from .modelos import PasoLugar, Sello, Usuario

log = logging.getLogger(__name__)


def _claves_viejas(db: Session, uid: int, vieja: str, fines: dict[str, str]) -> tuple[dict, dict]:
    """({clave: {place reached: [the old stamps that reached it, earliest first]}}, {clave: {place: first day}}): the last stop of each old stamp
    (the running one and the walking one of a place are two stamps), and the places passed."""
    sellos: dict[str, dict] = {}
    for viejo in lecturas.sellos_de(db, uid):   # oldest first; read once per request for every trip
        lugar = fines.get(datos_viaje.ruta_base(viejo.ruta)) if viejo.pais == vieja and viejo.idas is not None and viejo.idas >= 1 else None
        if lugar is not None:
            sellos.setdefault(viejo.clave, {}).setdefault(lugar, []).append(viejo)
    pasos: dict[str, dict] = {}
    for clave, lugar, fecha in _pasos_viejos(db, uid).get(vieja, ()):
        pasos.setdefault(clave, {})[lugar] = fecha
    return sellos, pasos


def _pasos_viejos(db: Session, uid: int) -> dict[str, list]:
    """{old zone: [(clave, place, first day)]} of the places the person passed in every zone an ordered trip replaces: one query for all of them."""
    viejas = [orden.replaced(z) for z in orden.TRIPS if orden.replaced(z)]

    def leer() -> dict[str, list]:
        por: dict[str, list] = {}
        for pais, clave, lugar, fecha in db.execute(sa.select(PasoLugar.pais, PasoLugar.clave, PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
                PasoLugar.usuario_id == uid, PasoLugar.pais.in_(viejas)).group_by(PasoLugar.pais, PasoLugar.clave, PasoLugar.lugar)):
            por.setdefault(pais, []).append((clave, lugar, fecha))
        return por
    return lecturas.recordar(db, ("pasos_viejos", uid), leer)


def _con_quien_vino(etapas: list[dict], base: str, propios: dict) -> Sello | None:
    """The old stamp of a stage delivered along with another one: the first old stamp of the NEXT stage in trip order that has one (Holbox comes
    with Cancún). Without any, the earliest old stamp of the person."""
    indice = next(i for i, e in enumerate(etapas) if e["id"] == base)
    for etapa in etapas[indice + 1:]:
        if propios.get(etapa["towns"][-1]["id"]):
            return propios[etapa["towns"][-1]["id"]][0]
    return min((v[0] for v in propios.values()), key=lambda x: (x.fecha, x.id), default=None)


def _por_entregar(db: Session, uid: int, zona: str) -> tuple[dict, dict, list[tuple[str, str]]]:
    """(old stamps, places passed, [(clave, stage id)] the person is still due in the ordered trip `zona`)."""
    vieja = orden.replaced(zona)
    if vieja is None:
        return {}, {}, []
    sellos, pasos = _claves_viejas(db, uid, vieja, orden.old_route_ends(zona))
    if not sellos and not pasos:
        return {}, {}, []
    ya = {(datos_viaje.ruta_base(s.ruta), s.clave) for s in lecturas.sellos_de(db, uid) if s.pais == zona}
    faltan = [(clave, base) for clave in sorted(set(sellos) | set(pasos))
              for base in orden.backfill_stages(zona, set(sellos.get(clave, {})) | set(pasos.get(clave, {}))) if (base, clave) not in ya]
    return sellos, pasos, faltan


def entregar(db: Session, uid: int, zona: str) -> list[str]:
    """Delivers to the person what they already did in the old zone, in the ordered trip `zona` (`orden.backfill_stages`: the stage of each old stamp,
    the new stamp places the old routes passed through, and the stages whose destination they passed). Returns the stage ids delivered now. Flushes.
    The app asks several screens at once: the person's row is locked and what is due is read again, so only one request delivers (the callers commit
    right after). If a group's arrival writes one of the stamps meanwhile, what is due is read once more."""
    if not _por_entregar(db, uid, zona)[2]:
        return []
    for _ in range(3):
        db.execute(sa.select(Usuario.id).where(Usuario.id == uid).with_for_update(key_share=True))
        lecturas.olvidar(db)   # another request may have delivered while this one waited
        sellos, pasos, faltan = _por_entregar(db, uid, zona)
        if not faltan:
            return []
        try:
            with db.begin_nested():
                _escribir(db, uid, zona, sellos, pasos, faltan)
            return [base for _, base in faltan]
        except IntegrityError:
            lecturas.olvidar(db)
    return []


def _escribir(db: Session, uid: int, zona: str, sellos: dict, pasos: dict, faltan: list[tuple[str, str]]) -> None:
    lista = orden.load(zona)["stages"]
    etapas = {s["id"]: s for s in lista}
    for clave, base in faltan:
        propios, vistos = sellos.get(clave, {}), pasos.get(clave, {})
        etapa = etapas[base]
        destino = etapa["towns"][-1]["id"]
        viejos = propios.get(destino) or [None]   # a stage with no old stamp of its own gets one stamp: the one it came with
        origen = viejos[0] or _con_quien_vino(lista, base, propios)
        for viejo in viejos:
            fecha = viejo.fecha if viejo else vistos.get(destino) or (origen.fecha if origen else min(vistos.values()))
            caminata = viejo is not None and datos_viaje.es_caminata(viejo.ruta)
            ruta = base + (datos_viaje.SUFIJO_CAMINATA if caminata else "")
            db.add(Sello(usuario_id=uid, pais=zona, ruta=ruta, clave=clave, grupo_nombre=(viejo or origen).grupo_nombre if (viejo or origen) else None,
                         fecha=fecha, idas=viejo.idas if viejo else 1, regresos=0,
                         de_paso=bool(viejo.de_paso) if viejo else True, ultima=viejo.ultima if viejo else fecha, ultimo_sentido="ida", relleno=True))
            existentes = set(db.scalars(sa.select(PasoLugar.lugar).where(PasoLugar.usuario_id == uid, PasoLugar.ruta == ruta, PasoLugar.clave == clave)))
            for t in etapa["towns"]:
                if t["id"] not in existentes:
                    db.add(PasoLugar(usuario_id=uid, pais=zona, ruta=ruta, clave=clave, lugar=t["id"], fecha=min(vistos.get(t["id"], fecha), fecha)))
    db.flush()


def premiar(db: Session, uid: int, hoy: date | None = None) -> None:
    """Stores right away the prizes (clothes, dances...) the delivered stamps are due, instead of waiting for the next activity or the daily job.
    Their notice is the backfill's own, so they are born handled (`avisado`: no chat line). Idempotent. Commits; never raises."""
    from . import premios   # lazy: premios reads the trip tables
    try:
        for p in premios.revisar(db, uid, hoy or date.today()):
            p.avisado = True
        db.commit()
    except Exception:   # noqa: BLE001 - prizes never break a page
        log.exception("viaje_relleno: premios de %s", uid)
        db.rollback()


def asegurar(db: Session, uid: int, hoy: date | None = None) -> None:
    """Delivers in every ordered trip that replaces a zone, and the prizes those stamps are due (now, and the first time the trip is opened after
    a delivery whose notice has not been shown). Commits only when something was delivered."""
    nuevas = [e for zona in orden.TRIPS if orden.replaced(zona) for e in entregar(db, uid, zona)]
    if nuevas:
        db.commit()
    if nuevas or any(s.relleno is True for s in lecturas.sellos_de(db, uid)):
        premiar(db, uid, hoy)


def aviso(db: Session, uid: int, zona: str, idioma: str, consumir: bool = True) -> dict | None:
    """The ONE notice of what the backfill delivered ({titulo, texto}), or None. Shown once: the stamps it talks about are marked as told (commits).
    `consumir` False: not marked (the notice of a move is joined to it and both are told all day; `viaje_mover.pendientes` marks it on the day after)."""
    filas = [s for s in lecturas.sellos_de(db, uid) if s.pais == zona and s.relleno is True]
    if not filas:
        return None
    etapas = orden.load(zona)["stages"]
    bases = {datos_viaje.ruta_base(f.ruta) for f in filas}
    entregadas = [e for e in etapas if e["id"] in bases]
    lugares = sum(len(e["towns"]) - 1 for e in entregadas)   # the stickers besides the place of each stamp
    nombre = lambda t: t["name_en"] if idioma == "en" else t["name"]   # noqa: E731
    sellos = ", ".join(nombre(e["towns"][-1]) for e in entregadas)
    if consumir:
        for f in filas:
            f.relleno = False
        db.commit()
    clave = ("viaje.relleno_x_uno" if lugares == 1 else "viaje.relleno_x") if lugares else "viaje.relleno_x_solo"
    return {"titulo": i18n.t("viaje.relleno_t", idioma), "texto": i18n.t(clave, idioma, sellos=sellos, n=lugares)}
