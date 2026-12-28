"""Friends, phase 5 (server side): what data.json says so the Chats tab knows where it opens and which number it carries."""
import pytest

from ayudas import csrf_de
from test_web_amigos import fuera, hacer_amigos, rel
from test_web_viaje_grupo import Mundo
from web import diseno_grupos, push
from web.modelos import Usuario


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def test_the_tab_numbers_count_friends_and_requests_waiting_not_the_ones_sent_or_declined(m):
    for nombre in ("Dani", "Elena", "Luis", "Mara"):
        fuera(m, nombre)
    hacer_amigos(m, "Dani", "Ana")
    rel(m, "Elena", "pedir", "Ana")
    rel(m, "Luis", "pedir", "Ana")
    rel(m, "Ana", "pedir", "Mara")
    rel(m, "Ana", "rechazar", "Luis")
    with m.ctx.sesiones() as db:
        ana = db.get(Usuario, m.ids["Ana"])
        assert diseno_grupos.amistades(db, ana) == {"amigos": 1, "pedidos": 1}
        assert diseno_grupos.amistades(db, db.get(Usuario, m.ids["Mara"])) == {"amigos": 0, "pedidos": 1}
        diseno_grupos.poner(db, m.ids["Ana"], True)
    assert m.cl["Ana"].get("/data.json").json()["ui"]["diseno_grupos"]["pedidos"] == 1


def test_the_friend_pushes_open_the_friends_part_of_chats(m, monkeypatch):
    urls = []
    monkeypatch.setattr(push, "notificar", lambda *args, **kw: urls.append(args[5]) or 1)
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "aceptar", "Dani")
    assert urls == ["/#chats/amigos", "/#chats/amigos"]


def test_the_group_page_offers_to_add_the_mates_who_are_not_friends_before_leaving(m):
    hacer_amigos(m, "Ana", "Beto")
    html = m.cl["Ana"].get(f"/grupos/{m.gid}").text
    assert 'id="salir-form"' in html and "salir_agregar.js" in html
    assert f'data-id="{m.ids["Carla"]}"' in html and f'data-id="{m.ids["Beto"]}"' not in html and 'data-rel="ninguna"' in html
    rel(m, "Ana", "pedir", "Carla")
    assert 'data-rel="enviada"' in m.cl["Ana"].get(f"/grupos/{m.gid}").text
    hacer_amigos(m, "Ana", "Carla")
    html = m.cl["Ana"].get(f"/grupos/{m.gid}").text
    assert "salir-form" not in html and "salir_agregar.js" not in html and f'action="/grupos/{m.gid}/salir" data-confirmar="' in html
    leave = m.cl["Beto"].post(f"/grupos/{m.gid}/salir", data={"csrf": csrf_de(m.cl["Beto"].get("/grupos/nuevo").text)})
    assert leave.status_code == 303   # leaving never depends on the offer
