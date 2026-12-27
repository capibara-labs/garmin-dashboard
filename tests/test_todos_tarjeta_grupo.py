"""The Hoy card of a group on a new trip carries «Tu parte» (what the viewer put into the stage under way), as the old routes' card did."""
import pytest

from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture
from web.modelos import DatoGarmin

pytestmark = pytest.mark.para_todos


def test_the_group_card_of_a_new_trip_says_how_much_each_one_put_in(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto"))
    assert m.elegir("", pais="yucatan_orden").status_code == 200
    with web_ctx.sesiones() as db:
        for quien, km in (("Ana", 12), ("Beto", 7)):
            db.add(DatoGarmin(usuario_id=m.ids[quien], tipo="actividad", clave="k" + quien, contenido={
                "startTimeLocal": "2026-11-20T07:00:00", "activityType": {"typeKey": "running"}, "distance": km * 1000, "duration": 3000}))
        db.commit()
    for quien, km in (("Ana", 12.0), ("Beto", 7.0)):
        card = m.cl[quien].get("/data.json").json()["ui"]["viajes_grupo"][0]
        assert card["mi_km"] == km and card["km"] == 19.0
    with web_ctx.sesiones() as db:   # somebody who put in nothing has no «Tu parte» line
        from web.modelos import MiembroGrupo, Usuario
        from web import auth
        nuevo = Usuario(correo="c@x.com", nombre="Carla", apellido="P")
        db.add(nuevo)
        db.flush()
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=nuevo.id))
        token = auth.crear_sesion(db, nuevo)
        db.commit()
    cl = m.ctx.cliente()
    cl.cookies.set(auth.COOKIE_SESION, token)
    assert "mi_km" not in cl.get("/data.json").json()["ui"]["viajes_grupo"][0]
