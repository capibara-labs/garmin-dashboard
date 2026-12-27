"""Pedro, 2026-12-26: the new trips and the new group screens are on for everybody (web/viajes_en_orden.PARA_TODOS), with nothing written in the
database; the admin can still turn them off for one person or group while the old code is there."""
import pytest

from test_pantallas_node import Mundo
from web import diseno_grupos, viajes_en_orden
from web.modelos import Grupo, Usuario, Viaje

pytestmark = pytest.mark.para_todos


def test_a_new_person_and_a_new_group_have_everything_on_without_anybody_touching_a_switch(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Nueva", con_datos=True)
    otro, _ = m.persona("Otra")
    m.grupo(uid, otro)
    with web_ctx.sesiones() as db:
        u, g = db.get(Usuario, uid), db.get(Grupo, m.gid)
        assert u.viajes_en_orden is None and u.diseno_grupos is None and g.viajes_en_orden is None   # nothing stored
        assert viajes_en_orden.persona_lo_tiene(u) and diseno_grupos.persona_lo_tiene(u) and viajes_en_orden.grupo_lo_tiene(g)
    d = cl.get("/api/viaje").json()
    assert d["paises"] == [] and len(d["orden"]["viajes"]) == 4
    assert "diseno_grupos" in cl.get("/data.json").json()["ui"]


def test_the_admin_can_still_turn_one_person_off_and_on_again(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Vuelve", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
        diseno_grupos.poner(db, uid, False)
    assert cl.get("/api/viaje").json()["paises"] and "diseno_grupos" not in cl.get("/data.json").json()["ui"]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    assert cl.get("/api/viaje").json()["paises"] == []


def test_a_group_half_way_on_an_old_route_moves_by_itself_for_every_member(web_ctx, monkeypatch):
    from ayudas import csrf_de
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto", con_datos=True)
    m.grupo(uid, bid)
    monkeypatch.setattr(viajes_en_orden, "PARA_TODOS", False)   # as it was before
    m.corre(uid, 23, 6.0, "a")
    m.corre(bid, 24, 5.0, "b")
    data = {"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "yucatan", "ruta": "chichen"}
    assert cl.post(f"/api/grupos/{m.gid}/viaje/elegir", data=data).status_code == 200
    antes = cl.get(f"/api/grupos/{m.gid}/viaje").json()["km"]
    monkeypatch.setattr(viajes_en_orden, "PARA_TODOS", True)   # and the day it is on for everybody
    for quien in (cb, cl):
        d = quien.get(f"/api/grupos/{m.gid}/viaje").json()
        trip = next(t for t in d["orden"]["viajes"] if t["activo"])
        etapa = next(e for e in trip["etapas"] if e["id"] == trip["ruta_actual"])
        assert trip["pais"] == "yucatan_orden" and etapa["km_hechos"] == pytest.approx(antes, abs=0.1) and trip["aviso"]
    with web_ctx.sesiones() as db:
        assert db.query(Viaje).filter_by(grupo_id=m.gid).one().pais == "yucatan_orden"
