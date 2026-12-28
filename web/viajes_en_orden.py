"""O2: the test switch «Viajes en orden (prueba)», per person and per group (docs/PLAN_VIAJES_EN_ORDEN.md).

On for everybody since 2026-12-26 (`PARA_TODOS`, Pedro's decision): None = on; only an explicit False, set by the admin from /admin, keeps a person or a
group in the old mode while the old code is still here. A route under way in an old zone moves by itself at the next read (web/viaje_mover.py).
"""
from sqlalchemy.orm import Session

from viaje import orden

from .modelos import Grupo, Usuario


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
