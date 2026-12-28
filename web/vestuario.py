"""Vestuario del monito en la web (docs/PLAN_VESTUARIO.md): lo que lleva puesto cada persona en una zona. Lógica, sin rutas.
Todo sale de `pasos_lugar` (por dónde pasó y cuándo, venga de un viaje personal o de uno de grupo): no hay tabla propia de lo que se ganó.
Solo sale lo que lleva puesto (ids de cosa): nunca ids de lugar ni fechas, y menos de otra persona. Lo que cada persona eligió
llevar (`vestuario_puesto`, V5) se lee con UNA consulta más para todas (y solo si alguien ganó algo); sin elección, la cosa más nueva de cada ranura."""
import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard import premios as motor_premios
from dashboard import vestuario as v
from viaje import orden
from viaje import vestuario as catalogo

from . import lecturas
from .modelos import Premio, VestuarioPuesto


def elecciones_de(db: Session, uids, zonas) -> dict:
    """Lo que eligieron llevar: {(uid, zona): {ranura: {"cosa": id|None, "ultima": id|None}}}. UNA consulta para todas las personas y zonas."""
    out: dict = {}
    for uid, zona, ranura, cosa, ultima in db.execute(sa.select(VestuarioPuesto.usuario_id, VestuarioPuesto.zona, VestuarioPuesto.ranura,
            VestuarioPuesto.cosa, VestuarioPuesto.ultima).where(VestuarioPuesto.usuario_id.in_(uids), VestuarioPuesto.zona.in_(zonas))):
        out.setdefault((uid, zona), {})[ranura] = {"cosa": cosa, "ultima": ultima}
    return out


def vieja_de(zona: str) -> str | None:
    """The old zone whose garments join the collection of `zona` (an ordered trip that replaces it), or None."""
    return orden.replaced(zona) if zona in orden.TRIPS else None


def nombre_corto(zona: str, idioma: str) -> str:
    """The short name of the place: an ordered trip that replaces an old zone keeps the old short name («Yucatán», «Holanda», «Camino de Santiago»)."""
    from viaje import cargar   # lazy: the package imports this module's siblings
    return cargar(vieja_de(zona) or zona, idioma)["corto"]


def unificar(zonas, visibles) -> list[str]:
    """`zonas` with every old zone replaced by the ordered trip that takes its place when the person sees it (`visibles`): one entry per place,
    in the order of the first appearance. An old zone whose trip is not seen stays as it is."""
    sustitutas = {orden.replaced(z): z for z in visibles if orden.replaced(z)}
    return list(dict.fromkeys(sustitutas.get(z, z) for z in zonas))


def unificada(db: Session, uid: int, zona: str) -> str:
    """`zona`, or the ordered trip that replaces it when the person sees that trip (a link or a form that still names the old zone lands on the place)."""
    from . import viajes_en_orden   # lazy: it imports the models
    nueva = orden.replacement(zona)
    return nueva if nueva is not None and nueva not in viajes_en_orden.zonas_ocultas(db, uid) else zona


def _fusionar(propia: list, vieja: list) -> list:
    """The collection of an ordered trip plus what was won in the zone it replaces: the old garments are added (an id in both is one garment, the new
    zone's entry with the oldest day), oldest first like `coleccion`; a tie puts the new zone's own first. An entry that comes only from the
    old zone says `viejo: True`."""
    por_cosa = {c["cosa"]: dict(c) for c in propia}
    for c in vieja:
        if c["cosa"] not in por_cosa:
            por_cosa[c["cosa"]] = dict(c, viejo=True)
            continue
        fechas = [f for f in (por_cosa[c["cosa"]]["fecha"], c["fecha"]) if f is not None]
        por_cosa[c["cosa"]]["fecha"] = min(fechas) if fechas else None
    return sorted(por_cosa.values(), key=lambda c: (c["fecha"] is None, c["fecha"] or 0, 1 if c.get("viejo") else 0))


def _validas(eleccion: dict | None, propia: list, total: list) -> dict:
    """The choices of one zone that still stand, in the terms of the merged collection: `ultima` must be the zone's own newest of the slot (what it was
    when chosen) or the merged one, and it is rewritten as the merged newest."""
    propias, totales = v.ultima_de(propia), v.ultima_de(total)
    return {r: {"cosa": e["cosa"], "ultima": totales[r]} for r, e in (eleccion or {}).items()
            if isinstance(e, dict) and r in totales and e.get("ultima") in (propias.get(r), totales[r])}


def _colecciones(db: Session, uids, zonas) -> tuple[dict, dict]:
    """({(uid, zona): [entries]}, {(uid, zona): (own, old)}): what each person won in each of `zonas`, oldest first (by place passed, or by clothing
    prizes in an ordered trip, which also takes in what was won in the zone it replaces: `_fusionar`) and, for such a trip, the two parts before
    merging. Two queries (places passed, clothing prizes)."""
    zonas = list(zonas)
    de_lugares = {z for z in zonas if z not in orden.TRIPS} | {x for z in zonas if (x := vieja_de(z))}
    de_numero = [z for z in zonas if z in orden.TRIPS]
    lugares: dict[tuple, list] = {}
    if de_lugares:
        for uid, cruzados in lecturas.lugares_cruzados(db, uids).items():
            for pais, lugar, fecha in cruzados:
                if pais in de_lugares:
                    lugares.setdefault((uid, pais), []).append((lugar, fecha))
    ropa: dict[tuple, list] = {}
    if de_numero:   # an ordered trip: the clothes are the clothing prizes won by number of stamps (never deleted), dated the day they were won
        for uid, zona, clave, fecha in db.execute(sa.select(Premio.usuario_id, Premio.zona, Premio.clave, Premio.fecha).where(
                Premio.usuario_id.in_(uids), Premio.zona.in_(de_numero), Premio.clave.in_(motor_premios.ROPA))):
            ropa.setdefault((uid, zona), []).append((clave, fecha))
    out, partes = {}, {}
    for uid in uids:
        for zona in zonas:
            if zona not in orden.TRIPS:
                out[(uid, zona)] = v.coleccion(zona, lugares.get((uid, zona), []))
                continue
            propia, vieja = v.coleccion(zona, ropa.get((uid, zona), [])), []
            if vieja_de(zona):
                vieja = v.coleccion(vieja_de(zona), lugares.get((uid, vieja_de(zona)), []))
                partes[(uid, zona)] = (propia, vieja)
            out[(uid, zona)] = _fusionar(propia, vieja) if vieja else propia
    return out, partes


def _elecciones_unidas(elecciones: dict, uid: int, zona: str, coleccion: list, partes: dict) -> dict | None:
    """The choices that apply to `zona`: its own and, for the slots with none, the ones made in the old zone it replaces (see `_validas`)."""
    if (uid, zona) not in partes:
        return elecciones.get((uid, zona))
    propia, vieja = partes[(uid, zona)]
    out = _validas(elecciones.get((uid, zona)), propia, coleccion)
    for ranura, e in _validas(elecciones.get((uid, vieja_de(zona))), vieja, coleccion).items():
        out.setdefault(ranura, e)
    return out


def elecciones_y_coleccion(db: Session, uid: int, zona: str) -> tuple[list, dict | None]:
    """(collection, choices that apply) of one person in `zona`, both ready for `dashboard.vestuario.puesto`: three queries at most."""
    colecciones, partes = _colecciones(db, [uid], [zona])
    coleccion = colecciones[(uid, zona)]
    todas = elecciones_de(db, [uid], [zona, *([vieja_de(zona)] if vieja_de(zona) else [])])
    return coleccion, _elecciones_unidas(todas, uid, zona, coleccion, partes)


def _puestos(db: Session, uids, zonas, elecciones: dict | None = None) -> dict:
    """{(uid, zona): ([ids de cosa], ¿tiene todas las de la zona?)} de lo que lleva cada persona en cada zona; una consulta de lo ganado y otra de
    lo elegido (solo si hay algo ganado). Solo las que llevan algo. `elecciones` {(uid, zona): {ranura: {cosa, ultima}}} reemplaza la lectura."""
    colecciones, partes = _colecciones(db, uids, zonas)
    if not any(colecciones.values()):
        return {}
    if elecciones is None:
        elecciones = elecciones_de(db, uids, [*zonas, *(x for z in zonas if (x := vieja_de(z)))])
    salida = {}
    for (uid, zona), ganadas in colecciones.items():
        if not ganadas:
            continue
        puesto = v.puesto(ganadas, _elecciones_unidas(elecciones, uid, zona, ganadas, partes))
        if puesto:
            salida[(uid, zona)] = (puesto, set(catalogo(zona)["cosas"]) <= {c["cosa"] for c in ganadas})
    return salida


def de_varias(db: Session, uids, zona: str | None) -> dict[int, list[str]]:
    """Lo que lleva puesto cada persona de `uids` en la zona `zona` (el país de la ruta que se mira): {uid: [ids de cosa]}, sin las personas que no
    llevan nada. Dos consultas para todas (lo ganado y lo elegido), nunca una por persona. Sin zona, o sin personas, no consulta."""
    uids = sorted(set(uids))
    if zona is None or not uids:
        return {}
    return {uid: p for (uid, _), (p, _c) in _puestos(db, uids, [zona]).items()}


def de_persona(db: Session, uid: int, zona: str | None) -> list[str]:
    """Lo que lleva puesto una persona en `zona`: [ids de cosa] (vacío si nada). Dos consultas."""
    return de_varias(db, [uid], zona).get(uid, [])


def de_zonas(db: Session, uid: int, zonas) -> dict[str, list[str]]:
    """Lo que lleva una persona en cada una de `zonas` (el pasaporte): {zona: [ids de cosa]}, solo las zonas donde lleva algo. Dos consultas."""
    return {z: p for (_, z), (p, _c) in _puestos(db, [uid], list(zonas)).items()}


def de_zonas_completo(db: Session, uid: int, zonas) -> tuple[dict[str, list[str]], set[str]]:
    """Como `de_zonas` y, además, las zonas donde la persona ya tiene TODAS las cosas («Vestuario completo»). Dos consultas."""
    por = _puestos(db, [uid], list(zonas))
    return {z: p for (_, z), (p, _c) in por.items()}, {z for (_, z), (_p, c) in por.items() if c}


def coleccion_de(db: Session, uid: int, zona: str) -> list:
    """What the person won in `zona`, oldest first (`dashboard.vestuario.coleccion`): by place passed, or, in an ordered trip, by the clothing prizes
    won by number of stamps plus what they won in the zone it replaces (`_fusionar`). Two queries."""
    return _colecciones(db, [uid], [zona])[0][(uid, zona)]


def colecciones_de(db: Session, uid: int, zonas) -> dict[str, list]:
    """What the person won in each of `zonas`, oldest first, with the day (`coleccion_de` for several zones): {zona: [{cosa, lugar, ranura, sobre, fecha}]}.
    Two queries (places passed, clothing prizes); it feeds «Así ibas» of the passport, the outfit on the day of a stamp."""
    zonas = list(zonas)
    por = _colecciones(db, [uid], zonas)[0]
    return {z: por[(uid, z)] for z in zonas}


def puesto_el_dia(coleccion: list, dia) -> list[str]:
    """The things worn on `dia` by default (the newest of each slot among what was already won that day); what the person chose to wear since does not apply."""
    return v.puesto([c for c in coleccion if c["fecha"] is not None and c["fecha"] <= dia])
