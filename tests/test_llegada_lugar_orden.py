"""An arrival in an ordered trip says the PLACE it reaches («Progreso»), not the stage name («Mérida a Progreso»): the card, its headline, the festejo data."""
import pytest

import viaje as datos_viaje
from viaje import orden
from web import viaje_estado
from web.viajes_orden import titular

ETAPAS = [("yucatan_orden", "yu_progreso", "Mérida a Progreso", "Progreso"), ("baja_california", "bc_ensenada", "Tijuana a Ensenada", "Ensenada"),
          ("camino_santiago", "cp_salas", "Oviedo a Salas", "Salas"), ("holanda_orden", "ho_kinderdijk", "La Haya a Kinderdijk", "Kinderdijk")]


@pytest.mark.parametrize("zona, etapa, nombre, lugar", ETAPAS)
def test_the_card_of_a_stage_carries_the_place_it_reaches(zona, etapa, nombre, lugar):
    assert zona in orden.TRIPS
    tarjeta = viaje_estado.vista_hoy(datos_viaje.cargar(zona, "es"), datos_viaje.ruta_de(zona, etapa), "ida", zona, None)
    assert tarjeta["ruta"] == nombre and tarjeta["lugar"] == lugar


def test_an_old_route_card_has_no_place_of_its_own():
    assert "lugar" not in viaje_estado.vista_hoy(datos_viaje.cargar("yucatan", "es"), datos_viaje.ruta_de("yucatan", "progreso"), "ida", "yucatan", None)


@pytest.mark.parametrize("propio, esperado", [(True, "¡Llegaste a Progreso!"), (False, "¡Tu grupo llegó a Progreso!")])
def test_the_headline_names_the_place_not_the_stage(propio, esperado):
    assert titular("llego", {"estado": "llego", "ruta": "Mérida a Progreso", "lugar": "Progreso"}, propio=propio)["pre"] == esperado
    assert titular("llego", {"estado": "llego", "ruta": "Progreso"}, propio=propio)["pre"] == esperado   # an old route: the route is the place


def test_the_trip_page_arrival_text_names_the_place():
    from types import SimpleNamespace
    from web import viaje as web_viaje
    pais = datos_viaje.cargar("yucatan_orden", "es")
    ruta = datos_viaje.ruta_de("yucatan_orden", "yu_progreso")
    request = SimpleNamespace(state=SimpleNamespace(t=lambda clave, **k: f"{clave}|{k.get('ruta', '')}", idioma="es", unidad="km"))
    textos = web_viaje.textos_viaje(request, pais=pais, ruta=ruta, pv=pais, rv=ruta, av={"km": ruta["km"], "pct": 100, "faltan": 0}, estado="llego", sentido="ida",
                                    ritmo=0, siguiente=None, previa=False, mirando=False, g=False, ritmo_llego="", ritmo_previa="", ritmo_empezar="")
    assert textos["llego_t"] == "¡Llegaste a Progreso!"
