"""The app reviewer's world (web/demo_mundo.py) with everything on."""
import pytest
import sqlalchemy as sa

from test_web_consultas_viaje import _contar
from test_web_demo import entrar_web, mundo  # noqa: F401 - the demo world fixture
from web.modelos import Grupo

pytestmark = pytest.mark.para_todos


def test_the_demo_world_is_born_in_the_new_trip_and_costs_little(mundo):   # noqa: F811
    """The app reviewer's account: no «your route moved» notice at the first look, and the same budget as the old world."""
    cl = mundo.cliente()
    entrar_web(cl)
    with mundo.sesiones() as db:
        gid = db.scalars(sa.select(Grupo)).one().id
    trip = cl.get(f"/api/grupos/{gid}/viaje").json()
    activo = next(t for t in trip["orden"]["viajes"] if t["activo"])
    assert activo["pais"] == "yucatan_orden" and "aviso" not in activo
    assert "aviso" not in next(t for t in cl.get("/api/viaje").json()["orden"]["viajes"] if t["pais"] == "yucatan_orden")
    cl.get("/api/viaje")
    assert len(_contar(mundo, cl, f"/api/grupos/{gid}/viaje")) <= 25   # with the clothes and pets of who runs on the map
    assert len(_contar(mundo, cl, "/api/viaje")) <= 24
