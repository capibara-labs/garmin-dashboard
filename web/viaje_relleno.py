"""Backfill of an ordered trip that takes the place of an old zone (docs/PLAN_VIAJES_EN_ORDEN.md, C1: the Camino).

Who already has the stamp of a place in the old zone receives everything of the stage that arrives at that place in the ordered trip: its stamp (same
origin, date and version) and the stickers of its towns, each with the day the person got there. Only data that already exists is copied, so nothing is
invented; a stage the person already has (in any version) is skipped. It is idempotent by its own data: running it twice, or turning the switch off and
on, delivers nothing twice and takes nothing away. The delivered stamps carry `Sello.relleno` = True until their ONE notice is shown (`aviso`).
Never `async`; the callers only run it for a person with the switch on."""
import sqlalchemy as sa
from sqlalchemy.orm import Session

import viaje as datos_viaje
from dashboard import i18n
from viaje import orden

from .modelos import PasoLugar, Sello


def entregar(db: Session, uid: int, zona: str) -> list[str]:
    """Delivers to the person what the stamps they hold in the old zone give in the ordered trip `zona`. Returns the stage ids delivered now. Flushes."""
    vieja = orden.replaced(zona)
    if vieja is None:
        return []
    viejos = db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == vieja, Sello.idas >= 1).order_by(Sello.fecha, Sello.id)).all()
    if not viejos:
        return []
    etapas = {s["towns"][-1]["id"]: s for s in orden.load(zona)["stages"]}
    ya = {(datos_viaje.ruta_base(r), c) for r, c in db.execute(sa.select(Sello.ruta, Sello.clave).where(Sello.usuario_id == uid, Sello.pais == zona))}
    pasos = {lugar: fecha for lugar, fecha in db.execute(sa.select(PasoLugar.lugar, sa.func.min(PasoLugar.fecha)).where(
        PasoLugar.usuario_id == uid, PasoLugar.pais == vieja).group_by(PasoLugar.lugar))}
    entregadas: list[str] = []
    for viejo in viejos:
        etapa = etapas.get(datos_viaje.ruta_base(viejo.ruta))
        if etapa is None or (etapa["id"], viejo.clave) in ya:
            continue
        ya.add((etapa["id"], viejo.clave))
        ruta = etapa["id"] + (datos_viaje.SUFIJO_CAMINATA if datos_viaje.es_caminata(viejo.ruta) else "")
        db.add(Sello(usuario_id=uid, pais=zona, ruta=ruta, clave=viejo.clave, grupo_nombre=viejo.grupo_nombre, fecha=viejo.fecha, idas=viejo.idas, regresos=0,
                     de_paso=viejo.de_paso, ultima=viejo.ultima, ultimo_sentido="ida", relleno=True))
        enlace = {(uid, ruta, viejo.clave, t["id"]) for t in etapa["towns"]}
        existentes = {(u, r, c, lg) for u, r, c, lg in db.execute(sa.select(PasoLugar.usuario_id, PasoLugar.ruta, PasoLugar.clave, PasoLugar.lugar).where(
            PasoLugar.usuario_id == uid, PasoLugar.ruta == ruta, PasoLugar.clave == viejo.clave))}
        for t in etapa["towns"]:
            if (uid, ruta, viejo.clave, t["id"]) not in existentes:
                db.add(PasoLugar(usuario_id=uid, pais=zona, ruta=ruta, clave=viejo.clave, lugar=t["id"], fecha=min(pasos.get(t["id"], viejo.fecha), viejo.fecha)))
        entregadas.append(etapa["id"])
    if entregadas:
        db.flush()
    return entregadas


def asegurar(db: Session, uid: int) -> None:
    """Delivers in every ordered trip that replaces a zone. Commits only when something was delivered."""
    nuevas = [e for zona in orden.TRIPS if orden.replaced(zona) for e in entregar(db, uid, zona)]
    if nuevas:
        db.commit()


def aviso(db: Session, uid: int, zona: str, idioma: str) -> dict | None:
    """The ONE notice of what the backfill delivered ({titulo, texto}), or None. Shown once: the stamps it talks about are marked as told. Commits."""
    filas = db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == zona, Sello.relleno.is_(True))).all()
    if not filas:
        return None
    etapas = orden.load(zona)["stages"]
    bases = {datos_viaje.ruta_base(f.ruta) for f in filas}
    entregadas = [e for e in etapas if e["id"] in bases]
    lugares = sum(len(e["towns"]) - 1 for e in entregadas)   # the stickers besides the place of each stamp
    nombre = lambda t: t["name_en"] if idioma == "en" else t["name"]   # noqa: E731
    sellos = ", ".join(nombre(e["towns"][-1]) for e in entregadas)
    for f in filas:
        f.relleno = False
    db.commit()
    clave = "viaje.relleno_x" if lugares else "viaje.relleno_x_solo"
    return {"titulo": i18n.t("viaje.relleno_t", idioma), "texto": i18n.t(clave, idioma, sellos=sellos, n=lugares)}
