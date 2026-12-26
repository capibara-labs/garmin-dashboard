"""C1 (docs/PLAN_VIAJES_EN_ORDEN.md): the Camino de Santiago as an ordered trip next to Baja California: the offer with several trips, the old Camino
finishing and entering the order, the backfill of the stamps people already have, and the prizes. The helpers are those of `test_viaje_etapas`."""
from datetime import date, timedelta

import sqlalchemy as sa

from dashboard.etapas import stage_km
from viaje import orden
from web import premios, viaje_estado, viaje_etapas, viaje_relleno, viajes_en_orden
from web.modelos import PasoLugar, Premio, Sello, Usuario
from ayudas import csrf_de, listo
from test_viaje_etapas import D0, correr, elegir, persona, prender, revisar, sellos, viaje_de

CAMINO = "camino_santiago"
BAJA = "baja_california"
EQUIPO = {s["id"]: s["km"] for s in orden.load(CAMINO)["stages"]}


def viaje_json(cl):
    return cl.get("/api/viaje").json()


def trip(d, zona=CAMINO):
    return next(x for x in d["orden"]["viajes"] if x["pais"] == zona)


def sembrar_viejo(web_ctx, uid, ruta, clave="p", dias=30):
    with web_ctx.sesiones() as db:
        fecha = D0 - timedelta(days=dias)
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta=ruta, clave=clave, fecha=fecha, idas=1, ultima=fecha))
        db.commit()


# ---- The offer with several ordered trips ----
def test_with_the_switch_on_both_ordered_trips_are_offered_and_the_old_camino_is_not(web_ctx):
    uid, cl = persona(web_ctx, "c1a@x.com", encendido=False)
    with web_ctx.sesiones() as db:   # a first arrival anywhere: from then on the countries are offered
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=D0 - timedelta(days=3), idas=1, ultima=D0 - timedelta(days=3)))
        db.commit()
    antes = viaje_json(cl)
    assert "camino_primitivo" in [p["id"] for p in antes["paises"]] and "orden" not in antes   # switch off: the app of today
    prender(web_ctx, uid)
    d = viaje_json(cl)
    assert [x["pais"] for x in d["orden"]["viajes"]] == [BAJA, CAMINO, "yucatan_orden", "holanda_orden"]
    assert "camino_primitivo" not in [p["id"] for p in d["paises"]] and "holanda" not in [p["id"] for p in d["paises"]]   # Y1: Holanda too
    assert len(trip(d)["etapas"]) == 8 and [p["km"] for p in trip(d)["piezas"]] == [round(212 / 3, 1), round(188 / 3, 1)]


def test_the_old_camino_routes_cannot_be_started_with_the_switch_on_but_can_with_it_off(web_ctx):
    uid, cl = persona(web_ctx, "c1b@x.com", encendido=False)
    assert elegir(cl, "salas", pais="camino_primitivo").status_code == 200
    with web_ctx.sesiones() as db:   # the route under way is left, as when abandoning
        viaje_estado.abandonar(db, db.get(Usuario, uid), "salas", D0)
    prender(web_ctx, uid)
    assert elegir(cl, "lugo", pais="camino_primitivo").status_code == 400
    assert viaje_de_pais(web_ctx, uid) == "camino_primitivo"   # nothing moved
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
    assert elegir(cl, "lugo", pais="camino_primitivo").status_code == 200


def viaje_de_pais(web_ctx, uid):
    with web_ctx.sesiones() as db:
        v = viaje_de(db, uid)
        return v.pais if v else None


def test_two_ordered_trips_each_keeps_where_it_was(web_ctx):
    uid, cl = persona(web_ctx, "c1c@x.com")
    assert elegir(cl, "", pais=CAMINO).status_code == 200
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 5.0)
    assert elegir(cl, "", pais=BAJA).status_code == 200
    assert viaje_de_pais(web_ctx, uid) == BAJA
    d = viaje_json(cl)
    assert trip(d, CAMINO)["etapas"][0]["estado"] == "a_medias" and trip(d, CAMINO)["etapas"][0]["km_hechos"] > 0
    assert trip(d, BAJA)["activo"] and not trip(d)["activo"]
    assert elegir(cl, "", pais=CAMINO).status_code == 200 and trip(viaje_json(cl))["ruta_actual"] == "cp_salas"


def test_the_first_stage_arrival_stamps_and_the_next_one_starts_by_itself(web_ctx):
    uid, cl = persona(web_ctx, "c1d@x.com")
    assert elegir(cl, "", pais=CAMINO).status_code == 200
    alone = stage_km(EQUIPO["cp_salas"], alone=True)
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, alone + 1.0)
    assert revisar(web_ctx, uid)["ruta"] == "cp_salas"
    d = trip(viaje_json(cl))
    assert d["ruta_actual"] == "cp_tineo" and d["etapas"][0]["hecha"] and d["etapas"][0]["escena"] == "llegada-salas"
    with web_ctx.sesiones() as db:
        assert set(sellos(db, uid)) == {"cp_salas"}


# ---- The old Camino under way finishes and enters the order ----
def test_a_route_of_the_old_camino_under_way_finishes_with_its_own_length_then_enters_the_order(web_ctx):
    uid, cl = persona(web_ctx, "c1e@x.com", encendido=False)
    assert elegir(cl, "salas", pais="camino_primitivo").status_code == 200
    prender(web_ctx, uid)
    d = viaje_json(cl)
    assert d["pais"]["id"] == "camino_primitivo" and d["ruta"]["id"] == "salas" and "camino_primitivo" in [p["id"] for p in d["paises"]]
    assert d["ruta"]["km"] == 47   # the old length, not a third
    assert elegir(cl, "salas", pais="camino_primitivo").status_code == 200   # confirming the one under way is allowed
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 47.5)
    assert revisar(web_ctx, uid)["ruta"] == "salas"
    with web_ctx.sesiones() as db:
        v = viaje_de(db, uid)
        assert v.pais == CAMINO and v.ruta == "cp_tineo"   # cp_salas came with the old stamp of Salas, so the order rule gives the next stage
        assert {"salas", "cp_salas"} <= set(sellos(db, uid))
    assert trip(viaje_json(cl))["ruta_actual"] == "cp_tineo"


# ---- Backfill ----
def test_whoever_has_the_stamp_of_a_place_receives_its_stage_with_the_town_stickers_once_and_one_notice(web_ctx):
    uid, cl = persona(web_ctx, "c1f@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "lugo")
    sembrar_viejo(web_ctx, uid, "fisterra", clave="g7")
    d0 = viaje_json(cl)
    assert "orden" not in d0
    with web_ctx.sesiones() as db:
        assert set(sellos(db, uid)) == {"lugo", "fisterra"}   # nothing delivered with the switch off
    prender(web_ctx, uid)
    d = viaje_json(cl)
    t = trip(d)
    assert {e["id"] for e in t["etapas"] if e["hecha"]} == {"cp_lugo", "cp_fisterra"}
    assert t["aviso"]["titulo"] and "Lugo" in t["aviso"]["texto"] and "Fisterra" in t["aviso"]["texto"] and "5" in t["aviso"]["texto"]   # 2 + 3 stickers besides the stamps
    assert "aviso" not in trip(viaje_json(cl))   # one notice, once
    with web_ctx.sesiones() as db:
        assert {s.ruta for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == CAMINO))} == {"cp_lugo", "cp_fisterra"}
        sticker = {(p.ruta, p.lugar) for p in db.scalars(sa.select(PasoLugar).where(PasoLugar.usuario_id == uid, PasoLugar.pais == CAMINO))}
        assert sticker == {("cp_lugo", "fonsagrada"), ("cp_lugo", "cadavo"), ("cp_lugo", "lugo"), ("cp_fisterra", "negreira"), ("cp_fisterra", "olveiroa"),
                           ("cp_fisterra", "cee"), ("cp_fisterra", "fisterra")}
        nuevo = db.scalar(sa.select(Sello).where(Sello.usuario_id == uid, Sello.ruta == "cp_fisterra"))
        assert nuevo.clave == "g7" and nuevo.fecha == D0 - timedelta(days=30) and nuevo.idas == 1   # the same origin and day
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello).where(Sello.usuario_id == uid, Sello.pais == "camino_primitivo")) == 2   # the old ones stay


def test_switching_off_and_on_loses_and_repeats_nothing(web_ctx):
    uid, cl = persona(web_ctx, "c1g@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "grandas")
    prender(web_ctx, uid)
    assert trip(viaje_json(cl))["aviso"]

    def estado():
        with web_ctx.sesiones() as db:
            return (sorted((s.ruta, s.clave) for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid))),
                    sorted((p.ruta, p.lugar) for p in db.scalars(sa.select(PasoLugar).where(PasoLugar.usuario_id == uid))))

    antes = estado()
    for encendido in (False, True, False, True):
        with web_ctx.sesiones() as db:
            viajes_en_orden.poner(db, "persona", uid, encendido)
        viaje_json(cl)
        assert estado() == antes
    assert "aviso" not in trip(viaje_json(cl))
    with web_ctx.sesiones() as db:   # a stamp won later in the old zone while off is delivered then, with its own notice
        viajes_en_orden.poner(db, "persona", uid, False)
    sembrar_viejo(web_ctx, uid, "santiago", dias=2)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    d = trip(viaje_json(cl))
    assert d["aviso"] and "Santiago" in d["aviso"]["texto"] and {e["id"] for e in d["etapas"] if e["hecha"]} == {"cp_grandas", "cp_melide", "cp_santiago"}


def test_a_backfilled_stamp_is_no_arrival_and_no_row_of_while_you_were_away(web_ctx):
    uid, cl = persona(web_ctx, "c1h@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "lugo", dias=1)
    prender(web_ctx, uid)
    viaje_json(cl)
    from web import mientras, viaje_llegada
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(Sello.relleno).where(Sello.usuario_id == uid, Sello.ruta == "cp_lugo")) is not None
        assert not [t for _, _, t in mientras._filas(db, uid, D0 - timedelta(days=10), D0, "es") if "Lugo" in t and "cp_" in t]
        ll = viaje_llegada.de(db, uid, "p", D0)
        assert ll is None or ll["ruta_id"] != "cp_lugo"


def test_a_stage_delivered_along_takes_the_day_and_group_of_the_next_stamp_not_the_earliest(web_ctx):
    uid, cl = persona(web_ctx, "c1y1a@x.com", encendido=False)
    with web_ctx.sesiones() as db:   # Salas long ago with a group, Pola de Allande recently with another one
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta="salas", clave="p", grupo_nombre="Viejos", fecha=D0 - timedelta(days=60),
                     idas=1, ultima=D0 - timedelta(days=60)))
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta="pola_allande", clave="p", grupo_nombre="Nuevos", fecha=D0 - timedelta(days=9),
                     idas=1, ultima=D0 - timedelta(days=9)))
        db.commit()
    prender(web_ctx, uid)
    viaje_json(cl)
    with web_ctx.sesiones() as db:
        por = sellos(db, uid)
        for ruta in ("cp_tineo", "cp_pola_allande"):   # Tineo came with Pola de Allande: its day and group, not the earliest stamp's
            assert (por[ruta].fecha, por[ruta].grupo_nombre) == (D0 - timedelta(days=9), "Nuevos"), ruta
        assert (por["cp_salas"].fecha, por["cp_salas"].grupo_nombre) == (D0 - timedelta(days=60), "Viejos")


def test_the_running_and_the_walking_old_stamp_of_a_place_are_both_kept(web_ctx):
    uid, cl = persona(web_ctx, "c1y1b@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "pola_allande", dias=20)
    sembrar_viejo(web_ctx, uid, "pola_allande__caminata", dias=5)
    prender(web_ctx, uid)
    viaje_json(cl)
    with web_ctx.sesiones() as db:
        por = sellos(db, uid)
        assert {"cp_pola_allande", "cp_pola_allande__caminata"} <= set(por)
        assert por["cp_pola_allande"].fecha == D0 - timedelta(days=20) and por["cp_pola_allande__caminata"].fecha == D0 - timedelta(days=5)
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello).where(Sello.usuario_id == uid, Sello.pais == CAMINO, Sello.ruta.like("cp_tineo%"))) == 1
    for _ in range(2):   # idempotent
        with web_ctx.sesiones() as db:
            assert viaje_relleno.entregar(db, uid, CAMINO) == []


# ---- Prizes ----
def test_prizes_by_number_of_stamps_in_the_ordered_camino(web_ctx):
    uid, cl = persona(web_ctx, "c1i@x.com")
    with web_ctx.sesiones() as db:
        for r in ("cp_salas", "cp_tineo", "cp_pola_allande"):
            db.add(Sello(usuario_id=uid, pais=CAMINO, ruta=r, clave="p", fecha=D0, idas=1, ultima=D0))
        db.commit()
        premios.revisar(db, uid, D0)
        db.commit()
        assert {p.clave for p in db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.zona == CAMINO))} == {"baile1", "botas", "baile2"}


def test_what_the_old_camino_gave_is_never_taken_away_in_the_ordered_one(web_ctx):
    uid, cl = persona(web_ctx, "c1j@x.com")
    with web_ctx.sesiones() as db:
        for clave, eleccion in (("baile1", None), ("baile2", None), ("baile3", None), ("mascota", "burro"), ("oro", None)):
            db.add(Premio(usuario_id=uid, zona="camino_primitivo", clave=clave, fecha=D0 - timedelta(days=40), eleccion=eleccion, avisado=True))
        db.commit()
        premios.revisar(db, uid, D0)
        db.commit()
        nuevos = {p.clave: p for p in db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.zona == CAMINO))}
        assert set(nuevos) == {"baile1", "baile2", "baile3", "mascota", "oro"} and nuevos["mascota"].eleccion == "burro"
        assert all(p.avisado and p.fecha == D0 - timedelta(days=40) for p in nuevos.values())   # silent, with the day it was won
        premios.revisar(db, uid, D0)   # again: nothing new
        assert db.scalar(sa.select(sa.func.count()).select_from(Premio).where(Premio.usuario_id == uid, Premio.zona == CAMINO)) == 5


def test_the_goal_stamp_of_lugo_has_gold_edge_and_medal(web_ctx):
    uid, cl = persona(web_ctx, "c1meta@x.com")
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais=CAMINO, ruta="cp_lugo", clave="p", fecha=D0, idas=1, ultima=D0))
        db.add(Sello(usuario_id=uid, pais=CAMINO, ruta="cp_salas", clave="p", fecha=D0, idas=1, ultima=D0))
        db.commit()
    hoja = next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == CAMINO)
    por = {s["ruta"]: s for s in hoja["sellos"]}
    assert por["cp_lugo"]["meta"] is True and por["cp_lugo"]["medalla"]["nombre"] and not por["cp_salas"]["meta"] and "medalla" not in por["cp_salas"]


# ---- The backfill leaves no holes (review of C1) ----
def entregado(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return sorted({s.ruta for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == CAMINO))})


def test_a_new_stamp_place_comes_with_the_next_stage_that_has_an_old_stamp(web_ctx):
    """Old routes to Pola pass through Tineo, and those to Santiago through Melide: whoever did that stretch gets them. Salas gives only itself."""
    for ruta, esperado in (("pola_allande", ["cp_pola_allande", "cp_tineo"]), ("santiago", ["cp_melide", "cp_santiago"]), ("salas", ["cp_salas"])):
        uid, cl = persona(web_ctx, f"c1h{ruta}@x.com", encendido=False)
        sembrar_viejo(web_ctx, uid, ruta)
        prender(web_ctx, uid)
        viaje_json(cl)
        assert entregado(web_ctx, uid) == sorted(esperado), (ruta, entregado(web_ctx, uid))


def test_pola_gives_tineo_and_pola_santiago_gives_melide_and_santiago_with_one_notice(web_ctx):
    uid, cl = persona(web_ctx, "c1i@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "pola_allande")
    sembrar_viejo(web_ctx, uid, "santiago", dias=5)
    prender(web_ctx, uid)
    d = trip(viaje_json(cl))
    assert {e["id"] for e in d["etapas"] if e["hecha"]} == {"cp_tineo", "cp_pola_allande", "cp_melide", "cp_santiago"}
    assert d["aviso"] and "Tineo" in d["aviso"]["texto"] and "Melide" in d["aviso"]["texto"]
    assert "aviso" not in trip(viaje_json(cl))
    with web_ctx.sesiones() as db:
        tineo = db.scalar(sa.select(Sello).where(Sello.usuario_id == uid, Sello.ruta == "cp_tineo"))
        assert tineo.fecha == D0 - timedelta(days=30) and tineo.idas == 1   # the day of the stamp it came with
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello).where(Sello.usuario_id == uid, Sello.ruta == "cp_tineo")) == 1


def test_a_place_passed_in_the_old_zone_gives_its_stage_without_duplicates(web_ctx):
    uid, cl = persona(web_ctx, "c1j@x.com", encendido=False)
    with web_ctx.sesiones() as db:   # passed Tineo on a route not finished: the old zone has the sticker, no stamp
        db.add(PasoLugar(usuario_id=uid, pais="camino_primitivo", ruta="pola_allande", clave="p", lugar="tineo", fecha=D0 - timedelta(days=9)))
        db.commit()
    prender(web_ctx, uid)
    viaje_json(cl)
    assert entregado(web_ctx, uid) == ["cp_tineo"]
    viaje_json(cl)
    prender(web_ctx, uid)
    viaje_json(cl)
    assert entregado(web_ctx, uid) == ["cp_tineo"]
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(Sello.fecha).where(Sello.usuario_id == uid, Sello.ruta == "cp_tineo")) == D0 - timedelta(days=9)


def test_the_old_route_is_matched_by_its_last_stop_not_by_its_id(web_ctx, monkeypatch):
    monkeypatch.setattr(orden, "old_route_ends", lambda zona: {"mi_ruta_a_lugo": "lugo", "salas": "salas", "pola_allande": "pola_allande"})
    uid, cl = persona(web_ctx, "c1k2@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "mi_ruta_a_lugo", clave="g4")
    prender(web_ctx, uid)
    viaje_json(cl)
    with web_ctx.sesiones() as db:
        filas = {(s.ruta, s.clave) for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == CAMINO))}
    assert filas == {("cp_lugo", "g4"), ("cp_grandas", "g4")}, filas   # found by its last stop; Grandas is no end in this data, so it comes with Lugo


def test_the_prizes_of_the_delivered_stamps_appear_once_and_none_is_announced_twice(web_ctx):
    uid, cl = persona(web_ctx, "c1l2@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "pola_allande")
    sembrar_viejo(web_ctx, uid, "lugo", dias=20)
    with web_ctx.sesiones() as db:   # the old zone already gave her a dance (told): it is copied silently
        db.add(Premio(usuario_id=uid, zona="camino_primitivo", clave="baile1", fecha=D0 - timedelta(days=20), avisado=True))
        db.commit()
    prender(web_ctx, uid)
    viaje_json(cl)
    with web_ctx.sesiones() as db:
        premios.revisar(db, uid, D0)
        premios.revisar(db, uid, D0)
        filas = db.scalars(sa.select(Premio).where(Premio.usuario_id == uid, Premio.zona == CAMINO)).all()
        claves = sorted(p.clave for p in filas)
        assert claves == sorted({"baile1", "botas", "baile2"}), claves   # 3 stamps (Tineo, Pola, Lugo): the dances and boots due, each once
        stamps = db.scalar(sa.select(sa.func.count()).select_from(Sello).where(Sello.usuario_id == uid, Sello.pais == CAMINO))
        assert stamps == 3   # Tineo with Pola, and Lugo (Grandas has no old stamp of its own)
        assert [p.clave for p in filas if p.clave == "baile1" and not p.avisado] == []   # the copied one is not announced again


# ---- Groups: what the group did with old routes counts, computed and never written ----
def vuelta(ruta, terminado=True, sentido="ida"):
    from web.modelos import ViajeTramo
    return ViajeTramo(ruta=ruta, desde=D0, cerrado=terminado, terminado=terminado, sentido=sentido)


def test_group_done_stages_from_old_laps_by_last_stop(web_ctx, monkeypatch):
    from dashboard import etapas
    from web import viaje_etapas, viaje_etapas_grupo as geg
    assert geg.terminadas([vuelta("lugo")], CAMINO) == {"cp_lugo"}
    assert geg.terminadas([vuelta("pola_allande")], CAMINO) == {"cp_tineo", "cp_pola_allande"}
    assert geg.terminadas([vuelta("pola_allande", terminado=False)], CAMINO) == set()   # an old route under way counts for nothing yet
    assert geg.terminadas([vuelta("pola_allande", sentido="regreso")], CAMINO) == set()
    assert geg.terminadas([vuelta("santiago"), vuelta("cp_salas")], CAMINO) == {"cp_melide", "cp_santiago", "cp_salas"}
    done = geg.terminadas([vuelta("salas"), vuelta("pola_allande"), vuelta("grandas"), vuelta("lugo")], CAMINO)
    assert done == {"cp_salas", "cp_tineo", "cp_pola_allande", "cp_grandas", "cp_lugo"}
    secuencia = orden.stage_ids(CAMINO)
    assert viaje_etapas.siguiente(CAMINO, [], done, "cp_lugo") == "cp_melide"   # continues from Melide, not from Salas
    assert etapas.offer(secuencia, done, "cp_melide").action == "do" and etapas.offer(secuencia, done, "cp_tineo").action == "repeat"
    assert etapas.offer(secuencia, done, "cp_santiago").action == "locked"
    with web_ctx.sesiones() as db:   # «times done»: at least once for what the old laps did, nothing written
        assert geg.veces(db, 99, CAMINO, [vuelta("lugo")]) == {"cp_lugo": 1}
    monkeypatch.setattr(orden, "old_route_ends", lambda zona: {"otra_ruta": "lugo", "salas": "salas", "pola_allande": "pola_allande", "grandas": "grandas"})
    assert geg.terminadas([vuelta("otra_ruta")], CAMINO) == {"cp_lugo"}   # a group route whose id differs: its last stop says what it is


def test_the_group_switch_off_and_on_changes_nothing_stored_and_a_late_member_gets_no_stamps(web_ctx):
    from web import viaje_etapas_grupo as geg
    tramos = [vuelta("lugo")]
    primero = geg.terminadas(tramos, CAMINO)
    assert geg.terminadas(tramos, CAMINO) == primero   # a pure computation: same answer every time, switch on or off
    uid, cl = persona(web_ctx, "c1late@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, "salas", clave="p")   # a member who only has his own stamp: the group's laps give him nothing
    prender(web_ctx, uid)
    viaje_json(cl)
    assert entregado(web_ctx, uid) == ["cp_salas"]
