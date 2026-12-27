"""The site painted in node with the real answers of everything on (production's mode): the first-run screens, a person on a new trip with prizes,
and a group on a new trip (running, walking, in miles). Twins of cases a, c and d of `test_pantallas_node.py`, which start an old route."""
import pytest

from ayudas import csrf_de, post_grupos
from test_pantallas_node import FUERA, HOY, Mundo, exigir, pintar
from web.modelos import Premio, Usuario

pytestmark = [pytest.mark.para_todos, pytest.mark.skipif(not __import__("shutil").which("node"), reason="no node")]

ZONA = "yucatan_orden"


def _empezar(cl, url="/api/viaje/elegir", **campos):
    datos = {"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": "", **campos}
    assert cl.post(url, data=datos).status_code == 200


def test_the_first_run_screens_paint_with_the_four_trips_on_offer(web_ctx):
    m = Mundo(web_ctx)
    _, cl = m.persona("Nueva")
    rutas = FUERA + ["#viaje/mio", "#viaje", "#juntos"]
    res = pintar(m.capturar(cl), rutas)
    exigir(res, rutas)


def test_a_person_on_a_new_trip_with_dances_and_an_unchosen_pet_paints_every_screen_of_it(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Viaja", con_datos=True)
    _empezar(cl)
    m.corre(uid, 24, 5.0, "v1")
    with web_ctx.sesiones() as db:
        db.add_all(Premio(usuario_id=uid, zona=ZONA, clave=c, fecha=HOY.date(), avisado=True) for c in ("baile1", "baile2", "mascota"))
        db.commit()
    rutas = FUERA + ["#viaje/mio", "#progreso/viaje", "#monito"]
    res = pintar(m.capturar(cl), rutas)
    exigir(res, rutas)


@pytest.mark.parametrize("version,unidades", [("correr", "km"), ("caminar", "mi")])
def test_a_group_on_a_new_trip_paints_its_screens_running_walking_and_in_miles(web_ctx, version, unidades):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    m.corre(uid, 23, 6.0, "g1")
    m.corre(bid, 24, 5.0, "g2")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).unidades = unidades
        db.commit()
    _empezar(cl, f"/api/grupos/{m.gid}/viaje/elegir", version=version)
    with web_ctx.sesiones() as db:
        db.add_all(Premio(usuario_id=uid, zona=ZONA, clave=c, fecha=HOY.date(), avisado=True) for c in ("baile1", "lentes"))
        db.commit()
    assert post_grupos(cb, f"/api/grupos/{m.gid}/chat", texto="¿Salimos mañana?").status_code == 200
    g = m.gid
    rutas = FUERA + ["#juntos", f"#juntos/{g}", f"#juntos/{g}/viaje", f"#juntos/{g}/chat", f"#juntos/{g}/corridas", f"#juntos/persona/{bid}", "#viaje/mio"]
    res = pintar(m.capturar(cl), rutas)
    exigir(res, rutas)
