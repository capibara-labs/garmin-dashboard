"""O2: the test switch «Viajes en orden (prueba)», per person and per group (docs/PLAN_VIAJES_EN_ORDEN.md).

On for everybody since 2026-12-26 (`PARA_TODOS`, Pedro's decision): None = on; only an explicit False, set by the admin from /admin, keeps a person or a
group in the old mode while the old code is still here. A route under way in an old zone moves by itself at the next read (web/viaje_mover.py).
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import viaje as datos_viaje
from viaje import orden

from .modelos import Grupo, Premio, Usuario, Viaje, ahora


PARA_TODOS = True   # the default of both switches (this one and web/diseno_grupos.py); the tests of the old mode set it to False (tests/conftest.py)


def encendido(valor: bool | None) -> bool:
    """What a stored switch means: nobody touched it (None) = the default."""
    return PARA_TODOS if valor is None else valor


def persona_lo_tiene(usuario: Usuario | None) -> bool:
    return usuario is not None and usuario.borrado is None and encendido(usuario.viajes_en_orden)


def grupo_lo_tiene(grupo: Grupo | None) -> bool:
    return grupo is not None and encendido(grupo.viajes_en_orden)


def ve_la_zona(usuario: Usuario | None, zona: str | None) -> bool:
    """Is `zona` an ordered trip this person has on? (the zones of `viaje.PAISES` are asked with `in PAISES`)"""
    return zona in orden.TRIPS and persona_lo_tiene(usuario)


def poner(db: Session, tipo: str, ident: int, prendido: bool) -> Usuario | Grupo | None:
    """Sets the switch on a person (`tipo="persona"`) or a group (`"grupo"`). None if it does not exist. Commits."""
    fila = db.get(Usuario if tipo == "persona" else Grupo, ident)
    if fila is None or (tipo == "persona" and fila.borrado is not None) or (tipo != "persona" and fila.directo):   # a direct chat is not a group
        return None
    fila.viajes_en_orden = prendido
    db.commit()
    if prendido and tipo == "persona":
        from . import viaje_relleno   # lazy: it reads the models of the trip
        viaje_relleno.asegurar(db, ident)   # what they already had in the old Camino counts from the first moment
    return fila


def zonas_ocultas(db: Session, uid: int) -> tuple:
    """The ordered trips this person does not see: all of them when the switch is off (what they won there stays stored; it just does not show)."""
    return () if persona_lo_tiene(db.get(Usuario, uid)) else orden.TRIPS


def zonas_reemplazadas(prendido: bool) -> set:
    """The zones of `viaje.PAISES` an ordered trip takes the place of (the old Camino) when the switch is on: their routes are no longer offered to
    start, anywhere (the picker, the automatic next route, the recommendations). Off: none, the app of today."""
    return {orden.replaced(z) for z in orden.TRIPS if orden.replaced(z)} if prendido else set()


def sin_reemplazadas(rutas_en, ocultas: set):
    """`rutas_en` (a country -> the routes that can be started there) without the countries an ordered trip replaces."""
    return lambda pais: [] if pais in ocultas else rutas_en(pais)


def puede_empezar_viejo(ocultas: set, pais: str, viaje) -> bool:
    """May a route of the old zone `pais` be chosen? Always, except for a replaced zone, where only the route already under way (it finishes with the
    map and length it started with) can be confirmed."""
    return pais not in ocultas or (viaje is not None and viaje.pais == pais and viaje.ruta is not None)


def vigente(viaje, pais: str) -> bool:
    """Is a route of the old zone `pais` under way in `viaje`? (the one old zone that may still be seen while the switch is on)."""
    return viaje is not None and viaje.pais == pais and viaje.ruta is not None


def sin_vigente(ocultas: set, viaje) -> frozenset:
    """The zones to leave out of the list of countries: the replaced ones, except the old zone whose route is still under way."""
    return frozenset(z for z in ocultas if not vigente(viaje, z))


def _vivos():
    """The live accounts: not deleted, not absorbed by a merge."""
    return (Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None))


def _premios_sin_copiar(db: Session) -> int:
    """People holding a prize (garment, dance, pet, gold) of an old zone that the ordered trip replacing it does not hold yet."""
    sin_copiar: set[int] = set()
    for zona in orden.TRIPS:
        vieja = orden.replaced(zona)
        if vieja is None:
            continue
        tienen = {}
        for uid, pais, clave in db.execute(select(Premio.usuario_id, Premio.zona, Premio.clave).where(Premio.zona.in_((vieja, zona)), Premio.clave != "inicio")
                                           .join(Usuario, Usuario.id == Premio.usuario_id).where(*_vivos())):
            tienen.setdefault(uid, {"vieja": set(), "nueva": set()})["vieja" if pais == vieja else "nueva"].add(clave)
        sin_copiar |= {uid for uid, k in tienen.items() if k["vieja"] - k["nueva"]}
    return len(sin_copiar)


def _sellos_sin_copiar(db: Session) -> int:
    """People with stamps or places in an old zone that the backfill (web/viaje_relleno.py) has not delivered to the ordered trip yet."""
    from . import viaje_relleno   # lazy: it reads the models of the trip
    from .modelos import PasoLugar, Sello
    viejas = {orden.replaced(z): z for z in orden.TRIPS if orden.replaced(z)}
    candidatos = set(db.scalars(select(Sello.usuario_id).where(Sello.pais.in_(viejas)).distinct()))
    candidatos |= set(db.scalars(select(PasoLugar.usuario_id).where(PasoLugar.pais.in_(viejas)).distinct()))
    vivos = set(db.scalars(select(Usuario.id).where(Usuario.id.in_(candidatos), *_vivos()))) if candidatos else set()
    return sum(1 for uid in vivos if any(viaje_relleno._por_entregar(db, uid, zona)[2] for zona in viejas.values()))   # noqa: SLF001


def reporte(db: Session) -> str:
    """Counts only (never names, emails or ids), for `web.cli modo-viejo-reporte`: is anybody still in the old trips mode? It decides whether that mode
    (the switches, web/viaje_mover.py, viaje/legado/) can be removed. Writes nothing."""
    from . import tubo
    n = lambda consulta: db.scalar(consulta) or 0   # noqa: E731
    personas = n(select(func.count()).select_from(Usuario).where(*_vivos()))
    viejas = {"viajes_en_orden": n(select(func.count()).select_from(Usuario).where(*_vivos(), Usuario.viajes_en_orden.is_(False))),
              "diseno_grupos": n(select(func.count()).select_from(Usuario).where(*_vivos(), Usuario.diseno_grupos.is_(False)))}
    grupos = n(select(func.count()).select_from(Grupo).where(Grupo.directo.is_(False), Grupo.viajes_en_orden.is_(False)))
    en_curso = select(func.count()).select_from(Viaje).where(Viaje.pais.in_(datos_viaje.PAISES), Viaje.ruta.is_not(None), Viaje.abandonado.is_not(True))
    personales = n(en_curso.where(Viaje.usuario_id.is_not(None)))
    de_grupo = n(en_curso.where(Viaje.grupo_id.is_not(None)))
    premios, sellos = _premios_sin_copiar(db), _sellos_sin_copiar(db)
    tubo_en_uso = tubo.usage(db, ahora())["using"]
    return "\n".join([
        f"personas vivas: {personas}",
        f"personas con viajes_en_orden apagado: {viejas['viajes_en_orden']}",
        f"personas con diseno_grupos apagado: {viejas['diseno_grupos']}",
        f"grupos con viajes_en_orden apagado: {grupos}",
        f"viajes en curso en una zona vieja ({', '.join(datos_viaje.PAISES)}): personales {personales}, de grupo {de_grupo}",
        f"personas con premios de una zona vieja sin copiar a su viaje en orden: {premios}",
        f"personas con sellos o lugares de una zona vieja sin copiar: {sellos}",
        f"cuentas que aún usan el tubo: {tubo_en_uso}",
        "se puede quitar el modo viejo: " + ("sí" if not (sum(viejas.values()) + grupos + personales + de_grupo + premios + sellos) else "no")])
