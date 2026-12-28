"""Findings of the usage simulation of the ordered trips (2026-12-26): #2 repeating a stage keeps the km of the stage under way."""
import pytest

from viaje import orden
from test_viaje_etapas import D0, ZONA, correr, elegir, persona, prender, terminar
from test_viaje_etapas_grupo import api as api_grupo, empezar as empezar_grupo, etapa as etapa_grupo, m  # noqa: F401

ORDEN = orden.stage_ids(ZONA)


def test_repeating_a_done_stage_right_after_an_arrival_keeps_the_km_of_the_stage_under_way(web_ctx):
    uid, cl = persona(web_ctx)
    assert elegir(cl, "").status_code == 200
    terminar(web_ctx, uid, D0)   # arrival at stage 1: stage 2 starts by itself (auto)
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 5.0)
    r = elegir(cl, ORDEN[0])   # «Repetir» the stage just done, the same day as the arrival
    assert r.status_code == 200
    viajes = r.json()["orden"]["viajes"][0]
    assert viajes["ruta_actual"] == ORDEN[0] and viajes["etapas"][1]["km_hechos"] == pytest.approx(5.0, abs=0.1)
    assert viajes["etapas"][0]["km_hechos"] == pytest.approx(0.0, abs=0.1)
    back = elegir(cl, ORDEN[1]).json()["orden"]["viajes"][0]
    assert back["ruta_actual"] == ORDEN[1] and back["etapas"][1]["km_hechos"] == pytest.approx(5.0, abs=0.1)


def test_a_group_repeating_a_done_stage_right_after_an_arrival_keeps_the_km_of_the_stage_under_way(m):  # noqa: F811
    empezar_grupo(m)
    m.corre("Ana", 21, 109 + 20)   # the team stage 1 (109 km) is done and 20 km of stage 2
    m.dia(21)
    assert api_grupo(m)["orden"]["viajes"][0]["ruta_actual"] == ORDEN[1]
    assert m.elegir(ORDEN[0], pais=ZONA).status_code == 200   # «Repetir»
    assert etapa_grupo(m, ORDEN[1])["km_hechos"] == pytest.approx(20.0, abs=0.2)
    assert m.elegir(ORDEN[1], pais=ZONA).status_code == 200
    assert etapa_grupo(m, ORDEN[1])["km_hechos"] == pytest.approx(20.0, abs=0.2)


# ---- #4: running/walking change only when a stage starts ----
def _seed_two_stamps_and_start_the_third(web_ctx):
    from test_viaje_etapas import empezar, sembrar_sello
    uid, cl = persona(web_ctx)
    for sid in ORDEN[:2]:
        sembrar_sello(web_ctx, uid, sid)
    empezar(web_ctx, uid, ORDEN[2])
    return uid, cl


def test_asking_for_walking_with_km_done_waits_for_the_next_stage_and_never_finishes_this_one(web_ctx):
    from test_viaje_etapas import sola, revisar, sellos, viaje_de
    uid, cl = _seed_two_stamps_and_start_the_third(web_ctx)
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 40.0)   # 40 of 60 km running; walking the stage is 30 km
    trip = elegir(cl, ORDEN[2], "caminar").json()["orden"]["viajes"][0]
    assert trip["version"] == "correr" and trip["version_siguiente"] == "caminar" and trip["ruta_actual"] == ORDEN[2]
    assert trip["etapas"][2]["estado"] == "en_curso" and trip["etapas"][2]["km_hechos"] == pytest.approx(40.0, abs=0.1)
    revisar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        assert ORDEN[2] not in {r.split("__")[0] for r in sellos(db, uid)}   # no stamp
        assert viaje_de(db, uid).ruta == ORDEN[2]
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, sola(ORDEN[2]) - 40.0 + 0.05)   # finishes the stage running
    revisar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).ruta == ORDEN[3] + "__caminata" and viaje_de(db, uid).version_siguiente is None


def test_with_no_km_done_the_version_changes_at_once(web_ctx):
    uid, cl = _seed_two_stamps_and_start_the_third(web_ctx)
    trip = elegir(cl, ORDEN[2], "caminar").json()["orden"]["viajes"][0]
    assert trip["version"] == "caminar" and trip["version_siguiente"] is None and trip["ruta_actual"] == ORDEN[2]


def test_a_stage_left_aside_with_km_resumes_in_its_own_version(web_ctx):
    from test_viaje_etapas import sola
    uid, cl = _seed_two_stamps_and_start_the_third(web_ctx)
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 40.0)
    assert elegir(cl, ORDEN[0]).status_code == 200   # «Repetir» the first leaves the third aside with its 40 km
    trip = elegir(cl, ORDEN[2], "caminar").json()["orden"]["viajes"][0]   # back to the third, asking for walking
    assert trip["ruta_actual"] == ORDEN[2] and trip["version"] == "correr" and trip["version_siguiente"] == "caminar"
    assert trip["etapas"][2]["km_hechos"] == pytest.approx(40.0, abs=0.1) and trip["etapas"][2]["faltan"] == pytest.approx(sola(ORDEN[2]) - 40.0, abs=0.1)


def test_a_group_asking_for_walking_with_km_done_waits_for_the_next_stage(m):  # noqa: F811
    empezar_grupo(m)
    m.corre("Ana", 21, 109 + 150)   # stage 2 is 192 km running, 96 walking: 150 km would finish it walking
    m.dia(21)
    assert api_grupo(m)["orden"]["viajes"][0]["ruta_actual"] == ORDEN[1]
    assert m.elegir(ORDEN[1], pais=ZONA, version="caminar").status_code == 200
    trip = api_grupo(m)["orden"]["viajes"][0]
    assert trip["ruta_actual"] == ORDEN[1] and trip["version"] == "correr" and trip["version_siguiente"] == "caminar"
    assert trip["etapas"][1]["estado"] == "en_curso" and trip["etapas"][1]["km_hechos"] == pytest.approx(150.0, abs=0.2)
    m.corre("Ana", 21, 43, clave="fin")
    m.dia(21)
    trip = api_grupo(m)["orden"]["viajes"][0]
    assert trip["ruta_actual"] == ORDEN[2] and trip["version"] == "caminar" and trip["version_siguiente"] is None


# ---- #5: the «¡Terminaste!» banner ----
def _banner(web_ctx, uid, hoy):
    from test_viaje_etapas import viaje_de
    from web import viaje_etapas
    from web.modelos import Usuario
    with web_ctx.sesiones() as db:
        trip = viaje_etapas.estado(db, db.get(Usuario, uid), viaje_de(db, uid), hoy)["viajes"][0]
        return trip["llego_meta"], trip["ultima_llegada"]


def test_the_arrival_banner_goes_after_seven_days(web_ctx):
    from datetime import timedelta
    uid, cl = _seed_two_stamps_and_start_the_third(web_ctx)
    from test_viaje_etapas import terminar
    terminar(web_ctx, uid, D0)   # arrival at the goal Cataviña
    assert _banner(web_ctx, uid, D0)[0] is True
    assert _banner(web_ctx, uid, D0 + timedelta(days=6))[0] is True
    llego_meta, ultima = _banner(web_ctx, uid, D0 + timedelta(days=7))
    assert llego_meta is False and ultima is not None   # the celebration data stays: a phone that never opened the app still celebrates it


def test_the_arrival_banner_goes_when_km_are_recorded_in_the_next_lap(web_ctx):
    from datetime import timedelta
    uid, cl = _seed_two_stamps_and_start_the_third(web_ctx)
    from test_viaje_etapas import terminar
    terminar(web_ctx, uid, D0)
    assert _banner(web_ctx, uid, D0 + timedelta(days=1))[0] is True   # a day later with no km: still there
    with web_ctx.sesiones() as db:
        correr(db, uid, D0 + timedelta(days=1), 2.0)
    llego_meta, ultima = _banner(web_ctx, uid, D0 + timedelta(days=1))
    assert llego_meta is False and ultima is not None


def test_the_group_arrival_banner_goes_after_seven_days_or_with_km(m):  # noqa: F811
    empezar_grupo(m)
    m.corre("Ana", 21, 109 + 192 + 180)   # up to the goal Cataviña
    m.dia(21)
    assert api_grupo(m)["orden"]["viajes"][0]["llego_meta"] is True
    m.dia(27)
    assert api_grupo(m)["orden"]["viajes"][0]["llego_meta"] is True
    m.dia(28)
    trip = api_grupo(m)["orden"]["viajes"][0]
    assert trip["llego_meta"] is False and trip["ultima_llegada"] is not None


def test_the_group_arrival_banner_goes_when_km_are_recorded_in_the_next_lap(m):  # noqa: F811
    empezar_grupo(m)
    m.corre("Ana", 21, 109 + 192 + 180)
    m.dia(21)
    assert api_grupo(m)["orden"]["viajes"][0]["llego_meta"] is True
    m.corre("Beto", 22, 3)
    m.dia(22)
    assert api_grupo(m)["orden"]["viajes"][0]["llego_meta"] is False


# ---- #7: the prizes due for old stamps arrive with the backfill, not in the next day's job ----
def _old_camino_stamps(web_ctx, correo):
    from datetime import timedelta
    from web.modelos import Sello
    uid, cl = persona(web_ctx, correo, encendido=False)
    with web_ctx.sesiones() as db:
        for ruta in ("salas", "pola_allande", "grandas"):
            db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta=ruta, clave="p", fecha=D0 - timedelta(days=30), idas=1, ultima=D0 - timedelta(days=30)))
        db.commit()
    return uid, cl


def _prizes_of(web_ctx, uid):
    from sqlalchemy import select
    from web.modelos import Premio
    with web_ctx.sesiones() as db:
        return {p.clave: p.avisado for p in db.scalars(select(Premio).where(Premio.usuario_id == uid, Premio.zona == "camino_santiago"))}


def test_prizes_due_for_old_stamps_are_delivered_when_the_switch_goes_on_without_chat_notices(web_ctx):
    from web import premios
    uid, cl = _old_camino_stamps(web_ctx, "p7a@x.com")
    prender(web_ctx, uid)   # `viajes_en_orden.poner`: no trip opened, no activity, no daily job
    ganados = _prizes_of(web_ctx, uid)
    with web_ctx.sesiones() as db:
        debidos = set(premios.calificados(db, uid).get("camino_santiago", []))
    assert debidos and set(ganados) >= debidos
    assert all(ganados[c] is True for c in debidos)   # handled: the only notice is the backfill's own
    again = {c for c in _prizes_of(web_ctx, uid)}
    cl.get("/api/viaje")
    assert {c for c in _prizes_of(web_ctx, uid)} == again   # once


def test_prizes_due_for_old_stamps_are_delivered_the_first_time_the_trip_is_opened(web_ctx):
    from web import viaje_relleno
    from web.modelos import Usuario
    uid, cl = _old_camino_stamps(web_ctx, "p7b@x.com")
    with web_ctx.sesiones() as db:   # the switch went on before this code existed: only the stamps were delivered
        db.get(Usuario, uid).viajes_en_orden = True
        db.commit()
        viaje_relleno.entregar(db, uid, "camino_santiago")
        db.commit()
    assert not _prizes_of(web_ctx, uid)
    cl.get("/api/viaje")
    assert _prizes_of(web_ctx, uid)


# ---- F-a: with the switch off the old Camino credential looks as in v412 ----
OLD_FIGURES = {"catedral": "catedral", "torre": "torre", "faro": "torre", "iglesia": "cruz", "presa": "cruz", "playa": "ola", "blowhole": "ola",
               "laguna": "ola", "pueblo": "casa", "clam": "almeja", "cirio": "cirio", "whale": "ballena", "metal_church": "torre",
               "mission": "mision", "farm_fields": "espiga", "sailboat": "vela", "sea_arch": "arco"}   # the table of v412


def test_the_old_camino_credential_keeps_its_figures_with_the_switch_off(web_ctx):
    import viaje as datos_viaje
    from ayudas import listo
    uid, cl = listo(web_ctx)
    zona = datos_viaje.cargar("camino_primitivo", "es")
    larga = max(zona["rutas"], key=lambda r: len(r["paradas"]))
    esperado = [OLD_FIGURES.get(d, "concha") for d in [zona["inicio"]["dibujo"], *[p["dibujo"] for p in larga["paradas"]]]]
    hoja = next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == "camino_primitivo")
    assert [c["figura"] for c in hoja["credencial"]["casillas"]] == esperado


# ---- #3: the passport with the switch on ----
def _hojas(cl):
    return {h["pais"]: h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"]}


def _old_stamp(web_ctx, uid, pais, ruta, clave="p", dias=30, regresos=0, nombre=None):
    from datetime import timedelta
    from web.modelos import Sello
    with web_ctx.sesiones() as db:
        f = D0 - timedelta(days=dias)
        db.add(Sello(usuario_id=uid, pais=pais, ruta=ruta, clave=clave, fecha=f, idas=1, regresos=regresos, ultima=f, grupo_nombre=nombre))
        db.commit()


def test_the_passport_lists_one_stamp_per_place_and_one_sheet_per_trip_with_the_switch_on(web_ctx):
    uid, cl = persona(web_ctx, "p3a@x.com", encendido=False)
    _old_stamp(web_ctx, uid, "yucatan", "progreso")
    _old_stamp(web_ctx, uid, "yucatan", "izamal")
    _old_stamp(web_ctx, uid, "camino_primitivo", "salas")
    _old_stamp(web_ctx, uid, "holanda", "keukenhof")
    antes = _hojas(cl)
    assert {"yucatan", "camino_primitivo", "holanda"} <= set(antes) and "yucatan_orden" not in antes   # switch off: as before
    prender(web_ctx, uid)
    d = cl.get("/api/viaje").json()["pasaporte"]
    hojas = {h["pais"]: h for h in d["hojas"]}
    assert not {"yucatan", "camino_primitivo", "holanda"} & set(hojas)   # nothing left to show there
    assert {"yucatan_orden", "camino_santiago", "holanda_orden"} <= set(hojas)
    nombres = [x["nombre"] for h in d["hojas"] for x in h["sellos"] if x["hecho"]]
    assert len(nombres) == len(set(nombres))   # one stamp per place
    assert d["total"] == len(nombres) and d["total"] == sum(1 for h in d["hojas"] for x in h["sellos"] if x["hecho"])
    n_yuc = sum(1 for x in hojas["yucatan_orden"]["sellos"] if x["hecho"])
    assert n_yuc == 2   # Progreso and Izamal, once each (the stamp of the stage that arrives there)


def test_the_passport_carries_versions_group_stamps_and_return_trips_to_the_one_sheet_of_each_place(web_ctx):
    uid, cl = persona(web_ctx, "p3b@x.com", encendido=False)
    _old_stamp(web_ctx, uid, "camino_primitivo", "pola_allande", dias=20)
    _old_stamp(web_ctx, uid, "camino_primitivo", "pola_allande__caminata", dias=5)
    _old_stamp(web_ctx, uid, "camino_primitivo", "lugo", clave="g7", nombre="Los Caminantes")
    _old_stamp(web_ctx, uid, "yucatan", "progreso", regresos=1)   # went and came back («⇄»): the new stamp says so
    _old_stamp(web_ctx, uid, "holanda", "ruta_que_ya_no_existe")   # no equivalent: kept
    prender(web_ctx, uid)
    d = cl.get("/api/viaje").json()["pasaporte"]
    hojas = {h["pais"]: h for h in d["hojas"]}
    camino = [x for x in hojas["camino_santiago"]["sellos"] if x["hecho"]]
    assert {x["ruta"] for x in camino} >= {"cp_pola_allande", "cp_pola_allande__caminata", "cp_lugo"}
    assert any(x.get("grupo") and x.get("grupo_nombre", x.get("nombre")) for x in camino)   # the group stamp is there once
    assert "camino_primitivo" not in hojas   # all of it has its equivalent in the ordered sheet
    assert not {"yucatan", "holanda"} & set(hojas)   # one sheet per place: never one for the old zone
    progreso = [x for x in hojas["yucatan_orden"]["sellos"] if x["hecho"]]
    assert [(x["ruta"], x["regresos"], x["dorado"]) for x in progreso] == [("yu_progreso", 1, True)]   # once, with its «⇄»
    assert not progreso[0]["escenas_regreso"]   # the ordered trip has no scene to replay for it
    assert any(x["hecho"] and x["ruta"] == "ruta_que_ya_no_existe" for x in hojas["holanda_orden"]["sellos"])   # no equivalent: not lost
    assert d["total"] == sum(1 for h in d["hojas"] for x in h["sellos"] if x["hecho"])


def test_the_old_gold_stamp_shows_in_the_ordered_sheet(web_ctx):
    from web.modelos import Premio
    uid, cl = persona(web_ctx, "p3c@x.com", encendido=False)
    with web_ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona="camino_primitivo", clave="oro", fecha=D0, avisado=True))
        db.commit()
    prender(web_ctx, uid)
    hojas = _hojas(cl)
    assert hojas["camino_santiago"]["oro"]["hecho"] is True
    assert all(hoja["oro"] is None for pais, hoja in hojas.items() if pais == "camino_primitivo")   # one gold stamp per trip


def test_with_the_switch_off_the_passport_is_as_before(web_ctx):
    uid, cl = persona(web_ctx, "p3d@x.com", encendido=False)
    _old_stamp(web_ctx, uid, "yucatan", "progreso")
    hojas = _hojas(cl)
    assert any(x["hecho"] and x["ruta"] == "progreso" for x in hojas["yucatan"]["sellos"]) and "yucatan_orden" not in hojas
