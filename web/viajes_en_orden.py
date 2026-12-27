"""O2: the test switch «Viajes en orden (prueba)», per person and per group (docs/PLAN_VIAJES_EN_ORDEN.md).

Off (None or False) for everyone. Nothing else in the app reads it yet. Only the admin turns it on, from /admin.
"""
from sqlalchemy.orm import Session

from viaje import orden

from .modelos import Grupo, Usuario


def persona_lo_tiene(usuario: Usuario | None) -> bool:
    return usuario is not None and usuario.borrado is None and bool(usuario.viajes_en_orden)


def grupo_lo_tiene(grupo: Grupo | None) -> bool:
    return grupo is not None and bool(grupo.viajes_en_orden)


def poner(db: Session, tipo: str, ident: int, encendido: bool) -> Usuario | Grupo | None:
    """Sets the switch on a person (`tipo="persona"`) or a group (`"grupo"`). None if it does not exist. Commits."""
    fila = db.get(Usuario if tipo == "persona" else Grupo, ident)
    if fila is None or (tipo == "persona" and fila.borrado is not None):
        return None
    fila.viajes_en_orden = encendido
    db.commit()
    if encendido and tipo == "persona":
        from . import viaje_relleno   # lazy: it reads the models of the trip
        viaje_relleno.asegurar(db, ident)   # what they already had in the old Camino counts from the first moment
    return fila


def zonas_ocultas(db: Session, uid: int) -> tuple:
    """The ordered trips this person does not see: all of them when the switch is off (what they won there stays stored; it just does not show)."""
    return () if persona_lo_tiene(db.get(Usuario, uid)) else orden.TRIPS


def zonas_reemplazadas(encendido: bool) -> set:
    """The zones of `viaje.PAISES` an ordered trip takes the place of (the old Camino) when the switch is on: their routes are no longer offered to
    start, anywhere (the picker, the automatic next route, the recommendations). Off: none, the app of today."""
    return {orden.replaced(z) for z in orden.TRIPS if orden.replaced(z)} if encendido else set()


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
