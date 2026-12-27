"""Moving a route of an old zone UNDER WAY to the ordered trip that replaces it (switch on): a person (docs/PLAN_VIAJES_EN_ORDEN.md). The group's part is
`test_mover_en_curso_grupo.py`. Old routes are the personal ones (a third of the team length is what the ordered stages measure alone)."""
from datetime import timedelta

import pytest
import sqlalchemy as sa

from dashboard.etapas import stage_km
from viaje import orden
from web import viaje_estado, viajes_en_orden
from web.modelos import AvisoOculto, Sello, Usuario, ViajeTramo
from ayudas import HOY
from test_viaje_etapas import D0, correr, elegir, persona, prender, sellos, viaje_de

# old zone, the old route (long enough to cross stages), the ordered trip, the stages in order
CASOS = [
    ("yucatan", "vuelta", "yucatan_orden", ("yu_progreso", "yu_izamal", "yu_chichen_itza")),
    ("holanda", "vuelta_holanda", "holanda_orden", ("ho_kinderdijk", "ho_maastricht", "ho_utrecht")),
    ("camino_primitivo", "fisterra", "camino_santiago", ("cp_salas", "cp_tineo", "cp_pola_allande")),
]
CORTA = [("yucatan", "chichen", "yucatan_orden", "yu_progreso"), ("holanda", "amsterdam", "holanda_orden", "ho_kinderdijk"),
         ("camino_primitivo", "grandas", "camino_santiago", "cp_salas")]


def largo(zona, sid, caminando=False):
    return stage_km(next(s["km"] for s in orden.load(zona)["stages"] if s["id"] == sid), alone=True, walking=caminando)


def empezar_viejo(cl, zona_vieja, ruta, version="correr"):
    r = elegir(cl, ruta, pais=zona_vieja, version=version)
    assert r.status_code == 200, r.text
    return r


def api(cl, idioma="es"):
    return cl.get("/api/viaje", headers={"Accept-Language": idioma}).json()


def trip(d, zona):
    return next(x for x in d["orden"]["viajes"] if x["pais"] == zona)


def etapas_por_id(d, zona):
    return {e["id"]: e for e in trip(d, zona)["etapas"]}


def con_viejo(web_ctx, correo, zona_vieja, ruta, km, version="correr", encendido=True, dia=D0):
    uid, cl = persona(web_ctx, correo, encendido=False)
    empezar_viejo(cl, zona_vieja, ruta, version)
    with web_ctx.sesiones() as db:
        if km:
            correr(db, uid, dia, km, "walking" if version == "caminar" else "running")
    if encendido:
        prender(web_ctx, uid)
    return uid, cl


# ---- Solo, running ----
@pytest.mark.parametrize("vieja, ruta, zona, primera", CORTA)
def test_km_below_the_first_stage_all_go_to_it_and_no_stamp(web_ctx, vieja, ruta, zona, primera):
    uid, cl = con_viejo(web_ctx, f"m1{vieja}@x.com", vieja, ruta, 10.0)
    d = api(cl)
    t = trip(d, zona)
    assert t["activo"] and t["ruta_actual"] == primera
    e = etapas_por_id(d, zona)[primera]
    assert e["estado"] == "en_curso" and e["km_hechos"] == 10.0 and e["km"] == round(largo(zona, primera), 1)
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).pais == zona and not [s for s in sellos(db, uid).values() if s.pais == zona]
    assert d["pais"]["id"] != vieja or "ruta_en_curso" not in d   # the old map is not the page of the trip any more


@pytest.mark.parametrize("vieja, ruta, zona, etapas", CASOS)
def test_km_over_one_stage_stamp_it_and_the_rest_goes_to_the_next(web_ctx, vieja, ruta, zona, etapas):
    primera = largo(zona, etapas[0])
    uid, cl = con_viejo(web_ctx, f"m2{vieja}@x.com", vieja, ruta, primera + 5.0)
    d = api(cl)
    por = etapas_por_id(d, zona)
    assert por[etapas[0]]["hecha"] and trip(d, zona)["ruta_actual"] == etapas[1] and por[etapas[1]]["km_hechos"] == 5.0
    with web_ctx.sesiones() as db:
        assert set(sellos(db, uid)) == {etapas[0]}


@pytest.mark.parametrize("vieja, ruta, zona, etapas", CASOS)
def test_km_over_several_stages_cross_them_all_in_order(web_ctx, vieja, ruta, zona, etapas):
    """The old route passed places before the move: the backfill delivers those stages first (existing rule), and the km go on top, crossing
    every stage line in order; the one under way is not done and every old tramo is gone from the old zone."""
    dos = largo(zona, etapas[0]) + largo(zona, etapas[1])
    uid, cl = con_viejo(web_ctx, f"m3{vieja}@x.com", vieja, ruta, dos + 2.0)
    d = api(cl)
    por = etapas_por_id(d, zona)
    actual = trip(d, zona)["ruta_actual"]
    assert por[actual]["estado"] == "en_curso" and not por[actual]["hecha"] and sum(e["hecha"] for e in por.values()) >= 2
    assert por[etapas[0]]["hecha"] and por[etapas[1]]["hecha"] or actual in etapas[:2]
    with web_ctx.sesiones() as db:
        assert len(sellos(db, uid)) >= 2 and viaje_de(db, uid).pais == zona
        assert all(orden.zone_of(t.ruta) == zona for t in db.scalars(sa.select(ViajeTramo)))


def test_old_stamps_are_delivered_first_and_the_move_goes_to_the_first_stage_not_done(web_ctx):
    uid, cl = persona(web_ctx, "m4@x.com", encendido=False)
    with web_ctx.sesiones() as db:   # the old stamp of Progreso (it also gives the stage of Progreso in the ordered trip)
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=D0 - timedelta(days=9), idas=1, ultima=D0 - timedelta(days=9)))
        db.commit()
    empezar_viejo(cl, "yucatan", "chichen")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 12.0)
    prender(web_ctx, uid)
    d = api(cl)
    assert etapas_por_id(d, "yucatan_orden")["yu_progreso"]["hecha"] and trip(d, "yucatan_orden")["ruta_actual"] == "yu_izamal"
    assert etapas_por_id(d, "yucatan_orden")["yu_izamal"]["km_hechos"] == 12.0


def test_walking_stays_walking_with_half_the_length(web_ctx):
    uid, cl = con_viejo(web_ctx, "m5@x.com", "holanda", "amsterdam", 6.0, version="caminar")
    d = api(cl)
    e = etapas_por_id(d, "holanda_orden")["ho_kinderdijk"]
    assert trip(d, "holanda_orden")["ruta_actual"] == "ho_kinderdijk" and e["version_etapa"] == "caminar" and e["km_hechos"] == 6.0
    assert e["km"] == round(largo("holanda_orden", "ho_kinderdijk", True), 1)
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).ruta == "ho_kinderdijk__caminata"


def test_the_return_direction_under_way_moves_its_km_too(web_ctx):
    uid, cl = persona(web_ctx, "m6@x.com", encendido=False)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta="salas", clave="p", fecha=D0 - timedelta(days=9), idas=1, ultima=D0 - timedelta(days=9)))
        db.commit()
    with web_ctx.sesiones() as db:
        viaje_estado.empezar(db, db.get(Usuario, uid), "camino_primitivo", "pola_allande", D0)
        viaje_estado.elegir(db, db.get(Usuario, uid), "salas", D0, "regreso")
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).sentido == "regreso"
        correr(db, uid, D0, 4.0)
    prender(web_ctx, uid)
    d = api(cl)
    por = etapas_por_id(d, "camino_santiago")
    assert por["cp_tineo"]["km_hechos"] == 4.0 and trip(d, "camino_santiago")["ruta_actual"] == "cp_tineo"   # Salas is done by the backfill: the first stage not done
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).sentido == "ida"


# ---- Late and edited runs, repeated reads, tramos ----
def test_a_back_dated_run_after_the_move_counts_once_and_repeated_reads_move_nothing(web_ctx):
    uid, cl = con_viejo(web_ctx, "m7@x.com", "yucatan", "chichen", 8.0)
    assert api(cl) and api(cl)
    with web_ctx.sesiones() as db:
        tramos = db.scalars(sa.select(ViajeTramo)).all()
        assert len(tramos) == 1 and tramos[0].ruta == "yu_progreso" and tramos[0].km_ruta == largo("yucatan_orden", "yu_progreso")
        correr(db, uid, D0 - timedelta(days=0), 4.0)   # a late sync of a run of the same day
    d = api(cl)
    assert etapas_por_id(d, "yucatan_orden")["yu_progreso"]["km_hechos"] == 12.0
    for _ in range(3):
        d = api(cl)
    assert etapas_por_id(d, "yucatan_orden")["yu_progreso"]["km_hechos"] == 12.0
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo)) == 1


def test_the_move_also_happens_at_the_card_of_today_and_in_the_arrival_check(web_ctx):
    uid, cl = con_viejo(web_ctx, "m8@x.com", "holanda", "keukenhof", 5.0)
    with web_ctx.sesiones() as db:
        hoy = viaje_estado.para_hoy(db, db.get(Usuario, uid), D0, set(), True)
        assert hoy is not None and hoy["zona"] == "holanda_orden"
        assert viaje_de(db, uid).pais == "holanda_orden"


def test_two_requests_at_once_move_only_once(web_ctx):
    uid, cl = con_viejo(web_ctx, "m9@x.com", "yucatan", "vuelta", 30.0)
    from web import viaje_mover
    with web_ctx.sesiones() as a, web_ctx.sesiones() as b:
        ua, ub = a.get(Usuario, uid), b.get(Usuario, uid)
        va, vb = viaje_estado._viaje_de(a, ua), viaje_estado._viaje_de(b, ub)
        assert va.ruta == vb.ruta == "vuelta"
        viaje_mover.persona(a, ua, va, D0)
        assert viaje_mover.persona(b, ub, vb, D0) is None   # the second one finds it moved
    with web_ctx.sesiones() as db:
        assert sorted(sellos(db, uid)) == ["yu_progreso"]


def test_only_the_open_old_tramo_moves_other_saved_routes_stay(web_ctx):
    uid, cl = persona(web_ctx, "m10@x.com", encendido=False)
    empezar_viejo(cl, "yucatan", "izamal")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 6.0)
    empezar_viejo(cl, "yucatan", "chichen")   # izamal is left with its 6 km saved
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 3.0)
    prender(web_ctx, uid)
    d = api(cl)
    assert etapas_por_id(d, "yucatan_orden")["yu_progreso"]["km_hechos"] == 3.0
    with web_ctx.sesiones() as db:
        viejos = [t for t in db.scalars(sa.select(ViajeTramo)) if orden.zone_of(t.ruta) is None]
        assert [(t.ruta, t.km_fijo) for t in viejos] == [("izamal", 6.0)]


# ---- Not moved ----
def test_a_person_with_the_switch_on_and_the_group_off_never_touches_the_group(web_ctx):
    from test_web_viaje_grupo import Mundo
    m = Mundo(web_ctx)
    assert m.elegir("progreso", "Ana").status_code == 200
    m.corre("Ana", 21, 3)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids["Ana"], True)
    m.dia(21)
    d = m.ver("Ana").json()
    assert "orden" not in d and d["pais"]["id"] == "yucatan"
    with web_ctx.sesiones() as db:
        from web.modelos import Viaje
        assert db.scalar(sa.select(Viaje.pais).where(Viaje.grupo_id == m.gid)) == "yucatan"


def test_an_abandoned_or_arrived_old_trip_is_not_moved_and_the_switch_off_changes_nothing(web_ctx):
    uid, cl = persona(web_ctx, "m11@x.com", encendido=False)
    empezar_viejo(cl, "yucatan", "chichen")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 4.0)
        viaje_estado.abandonar(db, db.get(Usuario, uid), "chichen", D0)
    api(cl)   # switch off: the app of today
    prender(web_ctx, uid)
    api(cl)
    with web_ctx.sesiones() as db:
        v = viaje_de(db, uid)
        assert v.pais == "yucatan" and v.ruta is None and v.abandonado   # nothing under way: nothing moved
        assert not [t for t in db.scalars(sa.select(ViajeTramo)) if orden.zone_of(t.ruta)]


def test_switch_off_with_no_old_route_under_way_does_not_move_and_asks_nothing_more(web_ctx):
    uid, cl = con_viejo(web_ctx, "m12@x.com", "yucatan", "chichen", 4.0, encendido=False)
    d = api(cl)
    assert d["ruta"]["id"] == "chichen" and "orden" not in d
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).pais == "yucatan" and viaje_de(db, uid).ruta == "chichen"


def test_turning_the_switch_off_after_the_move_loses_no_km(web_ctx):
    uid, cl = con_viejo(web_ctx, "m13@x.com", "yucatan", "chichen", 9.0)
    assert etapas_por_id(api(cl), "yucatan_orden")["yu_progreso"]["km_hechos"] == 9.0
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
    d = api(cl)   # the app of today does not crash and does not show the ordered trip
    assert "orden" not in d
    with web_ctx.sesiones() as db:
        v = viaje_de(db, uid)
        assert v.pais == "yucatan" and v.ruta is None
        assert [(t.ruta, t.km_fijo) for t in db.scalars(sa.select(ViajeTramo))] == [("yu_progreso", 9.0)]   # saved, in the stage, hidden
    prender(web_ctx, uid)
    d = api(cl)
    assert etapas_por_id(d, "yucatan_orden")["yu_progreso"]["km_hechos"] == 9.0


# ---- The notice ----
def test_the_notice_comes_once_in_spanish_english_and_miles(web_ctx):
    uid, cl = con_viejo(web_ctx, "m14@x.com", "holanda", "amsterdam", 12.0)
    es = trip(api(cl), "holanda_orden").get("aviso")
    assert es and "msterdam" in es["texto"] and "12" in es["texto"] and "Kinderdijk" in es["texto"] and "km" in es["texto"]
    assert trip(api(cl), "holanda_orden")["aviso"] == es   # told all that day, with the same words (the screen asks from two places)
    web_ctx.app.state.reloj = lambda: HOY + timedelta(days=1)
    assert "aviso" not in trip(api(cl), "holanda_orden")   # never on another day
    web_ctx.app.state.reloj = lambda: HOY
    assert "aviso" not in trip(api(cl), "holanda_orden")   # and deleted, not just hidden
    uid2, cl2 = con_viejo(web_ctx, "m15@x.com", "holanda", "amsterdam", 12.0)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid2).unidades = "mi"
        db.commit()
    en = trip(api(cl2, "en"), "holanda_orden").get("aviso")
    assert en and "Your trip to" in en["texto"] and "mi" in en["texto"] and "7.5" in en["texto"] and "Kinderdijk" in en["texto"]
    assert trip(api(cl2, "en"), "holanda_orden")["aviso"] == en
    web_ctx.app.state.reloj = lambda: HOY + timedelta(days=1)
    assert "aviso" not in trip(api(cl2, "en"), "holanda_orden")
    with web_ctx.sesiones() as db:
        assert db.scalars(sa.select(AvisoOculto).where(AvisoOculto.aviso_id.like("m%"))).all() == []


def test_the_notice_tells_the_stamp_won_in_the_move_and_joins_the_backfill_one(web_ctx):
    uid, cl = persona(web_ctx, "m16@x.com", encendido=False)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="holanda", ruta="keukenhof", clave="p", fecha=D0 - timedelta(days=9), idas=1, ultima=D0 - timedelta(days=9)))
        db.commit()
    empezar_viejo(cl, "holanda", "vuelta_holanda")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 20.0)   # the backfill gives ho_keukenhof (not first); the move crosses ho_kinderdijk (17 km)
    prender(web_ctx, uid)
    t = trip(api(cl), "holanda_orden")
    assert t["aviso"]["texto"].count("Kinderdijk") >= 1 and "sello" in t["aviso"]["texto"] and "Keukenhof" in t["aviso"]["texto"]   # one box, both told
    assert trip(api(cl), "holanda_orden")["aviso"] == t["aviso"]   # the joined box says the same all day
    web_ctx.app.state.reloj = lambda: HOY + timedelta(days=1)
    assert "aviso" not in trip(api(cl), "holanda_orden")   # the backfill's own box is spent with it: it never comes alone afterwards
    web_ctx.app.state.reloj = lambda: HOY
    assert "aviso" not in trip(api(cl), "holanda_orden")


# ---- The list of zones (picker) ----
def test_the_picker_does_not_list_a_replaced_zone_and_it_cannot_be_started(web_ctx):
    uid, cl = persona(web_ctx, "m17@x.com")
    with web_ctx.sesiones() as db:   # a first arrival anywhere: from then on the countries are offered
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=D0 - timedelta(days=3), idas=1, ultima=D0 - timedelta(days=3)))
        db.commit()
    assert elegir(cl, "", pais="baja_california").status_code == 200
    d = api(cl)
    assert d["paises"] == [] and "yucatan" not in [p["id"] for p in d["paises"]]
    d = cl.get("/api/viaje?pais=yucatan").json()
    assert d["pais"]["id"] != "yucatan" or d["paises"] == [] and d["estado"] != "en_camino"
    assert elegir(cl, "progreso", pais="yucatan").status_code == 400
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)
    assert "yucatan" in [p["id"] for p in api(cl)["paises"]]   # switch off: today's list



def test_km_saved_on_the_old_route_are_not_left_behind_they_complete_the_stage_and_go_on(web_ctx):
    uid, cl = persona(web_ctx, "m18@x.com", encendido=False)
    empezar_viejo(cl, "yucatan", "chichen")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 40.0)
        viaje_estado.abandonar(db, db.get(Usuario, uid), "chichen", D0)
    empezar_viejo(cl, "yucatan", "chichen")   # 40 km saved + a new open tramo
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 5.0)
    prender(web_ctx, uid)
    d = api(cl)
    por = etapas_por_id(d, "yucatan_orden")
    assert por["yu_progreso"]["hecha"] and trip(d, "yucatan_orden")["ruta_actual"] == "yu_izamal"
    assert abs(por["yu_izamal"]["km_hechos"] - (45.0 - largo("yucatan_orden", "yu_progreso"))) < 0.1
    with web_ctx.sesiones() as db:
        assert [t.ruta for t in viaje_estado._tramos(db, viaje_de(db, uid))][-1] == "yu_izamal" and not viaje_estado._tramos(db, viaje_de(db, uid))[-1].cerrado
        assert not [t for t in db.scalars(sa.select(ViajeTramo)) if orden.zone_of(t.ruta) is None]   # nothing stays hidden in the old zone


def test_a_lap_already_finished_on_the_old_route_is_not_counted_again(web_ctx):
    uid, cl = persona(web_ctx, "repite@x.com", encendido=False)
    empezar_viejo(cl, "yucatan", "progreso")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 31.0)
        assert viaje_estado.revisar(db, db.get(Usuario, uid), HOY) is not None   # arrived at the old Progreso
    empezar_viejo(cl, "yucatan", "progreso")   # and doing it again
    with web_ctx.sesiones() as db:
        antes = viaje_estado.km_actual(db, db.get(Usuario, uid), viaje_de(db, uid))
    prender(web_ctx, uid)
    d = api(cl)
    t = trip(d, "yucatan_orden")
    en_curso = next(e for e in t["etapas"] if e["id"] == t["ruta_actual"])
    assert t["ruta_actual"] == "yu_izamal" and en_curso["km_hechos"] == round(antes, 1) < 30   # the stamp of the first lap counts, its km do not come back


@pytest.mark.parametrize("guardados, dice, no_dice", [(25.0, "ganaste el sello de Progreso", "Izamal"), (80.0, "ganaste 2 sellos", "Progreso")])
def test_the_notice_names_the_stamp_that_was_won_not_the_stage_that_follows(web_ctx, guardados, dice, no_dice):
    uid, cl = persona(web_ctx, "nombra@x.com", encendido=False)
    empezar_viejo(cl, "yucatan", "vuelta")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, guardados)
    empezar_viejo(cl, "yucatan", "chichen")
    empezar_viejo(cl, "yucatan", "vuelta")   # back on it: those km are saved ones
    prender(web_ctx, uid)
    texto = trip(api(cl), "yucatan_orden")["aviso"]["texto"]
    primero = texto.split(".")[1]
    assert dice in primero and no_dice not in primero, texto
