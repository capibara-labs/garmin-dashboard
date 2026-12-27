"""With everything on, a prize just won shows its «new» globito on the Hoy card of a new trip too (it did only on the old routes)."""
from datetime import timedelta

import pytest

from ayudas import listo
from dashboard import validar
from test_web_viaje_hoy import token
from web import premios
from web.modelos import Premio

pytestmark = pytest.mark.para_todos


@pytest.mark.parametrize("zona", ["yucatan_orden", "baja_california"])
def test_hoy_card_of_a_new_trip_brings_the_prize_globito(web_ctx, zona):
    uid, cl = listo(web_ctx)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": zona, "ruta": ""}).status_code == 200
    with web_ctx.sesiones() as db:
        hoy = web_ctx.app.state.reloj().date()
        premios.revisar(db, uid, hoy - timedelta(days=9))   # the «first revision» mark, long before
        db.add(Premio(usuario_id=uid, zona=zona, clave="baile1", fecha=hoy, avisado=True))
        db.commit()
    datos = cl.get("/data.json").json()
    paso = datos["ui"]["viaje"]["paso"]
    assert paso["zona"] == zona and paso["cosa"] == f"premio_{zona}_baile1" and paso["titulo"].startswith("¡Nuevo baile")
    assert validar._premio_vale(paso)


def test_no_globito_without_a_new_prize(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.post("/api/viaje/elegir", data={"csrf": token(cl), "pais": "yucatan_orden", "ruta": ""}).status_code == 200
    assert "paso" not in cl.get("/data.json").json()["ui"]["viaje"]
