"""One place, one chip in «Mi monito» (and everywhere that lists the garments): an ordered trip that replaces an old zone (the Camino) holds what
the person won in the old zone too, and nothing they won is lost: garments, chosen garments, dances and pet."""
from datetime import date, timedelta

import pytest

from viaje import orden
from web import premios, viajes_en_orden
from web import vestuario as vestuario_web
from web.modelos import PasoLugar, Premio, Sello, VestuarioPuesto
from ayudas import csrf_de, listo

NUEVA, VIEJA = "camino_santiago", "camino_primitivo"
HOY = date(2026, 12, 20)


def alguien_que_gano_en_las_dos(web_ctx, sellos=2, viejos=("grado", "salas", "tineo", "fonsagrada")):
    """A person with the ordered trips on who won things in the old Camino (places `viejos`) and, with `sellos` stamps, in the new one."""
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
        db.add_all(PasoLugar(usuario_id=uid, pais=VIEJA, ruta="x", clave="p", lugar=l, fecha=HOY - timedelta(days=30)) for l in viejos)
        premios.revisar(db, uid, HOY - timedelta(days=9))
        for k, sid in enumerate(orden.stage_ids(NUEVA)[:sellos]):
            db.add(Sello(usuario_id=uid, pais=NUEVA, ruta=sid, clave="p", fecha=HOY - timedelta(days=5 - k), idas=1, ultima=HOY - timedelta(days=5 - k)))
        db.flush()
        premios.revisar(db, uid, HOY)
        db.commit()
    return uid, cl


@pytest.mark.para_todos
def test_one_chip_per_place_with_the_short_name(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx)
    r = cl.get("/api/monito").json()
    assert r["zonas"] == [{"id": NUEVA, "nombre": "Camino de Santiago"}] and r["zona"] == NUEVA
    assert cl.get("/api/monito?zona=" + VIEJA).json()["zona"] == NUEVA   # a link to the old zone lands on the place


@pytest.mark.para_todos
def test_old_garments_won_join_the_new_collection(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx)
    r = cl.get("/api/monito?zona=" + NUEVA).json()
    estados = {c["id"]: c["estado"] for c in r["cosas"]}
    assert [c["id"] for c in r["cosas"]] == ["botas", "mochila", "sombrero", "baston", "cinta_roja"]   # the new zone's own, then the old ones won
    assert estados["botas"] != "candado" and estados["mochila"] != "candado" and estados["sombrero"] == "candado"   # one «botas», won in both
    assert estados["baston"] != "candado" and estados["cinta_roja"] != "candado"
    assert "calabaza" not in estados   # not won in the old zone: it can no longer be won
    assert r["cuenta"] == "4 de 5" and r["completo"] is False
    viejo = next(c for c in r["cosas"] if c["id"] == "baston")
    assert viejo["lugar"] == "Grado" and viejo["fecha"] and "estado" in viejo


@pytest.mark.para_todos
def test_only_the_old_zone_has_things_still_one_chip(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx, sellos=0, viejos=("grado",))
    r = cl.get("/api/monito").json()
    assert [z["id"] for z in r["zonas"]] == [NUEVA]
    assert [c["id"] for c in r["cosas"] if c["estado"] != "candado"] == ["baston"] and r["viste"] == ["baston"]


@pytest.mark.para_todos
def test_wear_an_old_garment_from_the_old_zone_name(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx)
    csrf = csrf_de(cl.get("/ajustes").text)
    r = cl.post("/api/monito/poner", data={"csrf": csrf, "zona": VIEJA, "ranura": "mano", "cosa": ""}).json()   # the old name lands on the place
    assert r["zona"] == NUEVA and "baston" not in r["viste"]
    with web_ctx.sesiones() as db:
        assert db.query(VestuarioPuesto).filter_by(usuario_id=uid, zona=NUEVA, ranura="mano").one().cosa is None
        assert vestuario_web.de_persona(db, uid, NUEVA) == r["viste"]   # the map, group and package agree with Mi monito
        assert "baston" not in vestuario_web.de_zonas(db, uid, [NUEVA])[NUEVA]


@pytest.mark.para_todos
def test_a_choice_made_in_the_old_zone_is_kept(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx)
    with web_ctx.sesiones() as db:   # in the old zone they had taken the stick off
        db.add(VestuarioPuesto(usuario_id=uid, zona=VIEJA, ranura="mano", cosa=None, ultima="baston"))
        db.commit()
    r = cl.get("/api/monito?zona=" + NUEVA).json()
    assert "baston" not in r["viste"] and "cinta_roja" not in r["viste"]
    with web_ctx.sesiones() as db:
        assert "baston" not in vestuario_web.de_persona(db, uid, NUEVA)


@pytest.mark.para_todos
def test_dances_and_pet_won_in_the_old_zone_are_not_lost(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx, sellos=1)
    with web_ctx.sesiones() as db:   # won in the old zone, never copied (nothing ran the revision since)
        db.add_all([Premio(usuario_id=uid, zona=VIEJA, clave="baile2", fecha=HOY, avisado=True),
                    Premio(usuario_id=uid, zona=VIEJA, clave="mascota", fecha=HOY, avisado=True, eleccion="burro"),
                    VestuarioPuesto(usuario_id=uid, zona=VIEJA, ranura="baile", cosa="baile2")])
        db.commit()
    r = cl.get("/api/monito?zona=" + NUEVA).json()
    assert [b["estado"] for b in r["bailes"]][1] == "elegido" and r["baile"] == 2
    assert r["mascota"]["elegida"] == "burro"
    with web_ctx.sesiones() as db:
        assert premios.bailes_de(db, [uid], NUEVA)[uid] == 2
        assert premios.mascotas_de(db, [uid], NUEVA)[uid] == "burro"


@pytest.mark.para_todos
def test_native_package_one_chip_with_what_was_won_in_both(web_ctx):
    uid, cl = alguien_que_gano_en_las_dos(web_ctx)
    p = cl.get("/api/app/monito?bajar=1").json()
    assert [(z["id"], z["nombre"]) for z in p["zonas"]] == [(NUEVA, "Camino de Santiago")] and p["zona_inicial"] == NUEVA
    assert "baston" in p["zonas"][0]["viste"] or "cinta_roja" in p["zonas"][0]["viste"]


def test_old_mode_keeps_the_old_zone(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
        db.add(PasoLugar(usuario_id=uid, pais=VIEJA, ruta="x", clave="p", lugar="grado", fecha=HOY))
        db.commit()
    assert [z["id"] for z in cl.get("/api/monito").json()["zonas"]] == [VIEJA]
