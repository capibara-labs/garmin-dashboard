"""What a person notices with everything on (production's mode), on the new trips: each test is the new-mode twin of an old test that set its scene
in an old zone (`yucatan`, `holanda`, `camino_primitivo`), which cannot be started any more."""
from datetime import date, timedelta

import pytest
import sqlalchemy as sa

from test_sim6_f2_mientras import visita
from test_viaje_etapas import D0, correr, elegir, persona, revisar, viaje_de
from test_web_avisos_grupo import camina, cuerpos, a_quienes, m as grupo_con_push  # noqa: F401 - fixture
from test_web_moderation_block import bloquear
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture of that file
from web import viaje_etapas
from web.modelos import ChatMensaje, DatoGarmin, Sello, Usuario

pytestmark = [pytest.mark.para_todos, pytest.mark.usefixtures("long_by_hand")]

ZONA = "yucatan_orden"


def _trip(m, quien="Ana"):
    cuerpo = m.ver(quien).json()
    return next(t for t in cuerpo["orden"]["viajes"] if t["activo"]), cuerpo


def _lineas_de_chat(m):
    with m.ctx.sesiones() as db:
        return [(c.dato or {}).get("tipo") + ":" + (c.dato or {}).get("lugar", "") for c in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == m.gid))
                if (c.dato or {}).get("tipo") in ("ciudad", "llegada")]


# ---- notifications and the chat's system lines ----
def test_crossing_a_town_and_arriving_say_it_once_in_the_chat_and_by_push_in_each_unit(grupo_con_push):  # noqa: F811
    m = grupo_con_push
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Beto"]).unidades = "mi"
        db.commit()
    assert m.elegir("", pais=ZONA, version="caminar").status_code == 200
    etapa = next(e for e in _trip(m)[0]["etapas"] if e["id"] == "yu_progreso")
    primero, ultimo = etapa["pueblos"][0]["km"], etapa["km"]
    camina(m, "Ana", primero + 1)
    assert "ciudad:Dzibilchaltún" in _lineas_de_chat(m) and _lineas_de_chat(m).count("ciudad:Dzibilchaltún") == 1
    pushes = [c for c in cuerpos(m) if c.startswith("¡Pasaron por Dzibilchaltún!")]
    assert len(pushes) == 2 and any(" mi " in c for c in pushes) and any(" km " in c for c in pushes)   # the group's and each person's unit
    assert cuerpos(m).count("Pasaron por Dzibilchaltún. Ganaron su postal.") == 1   # who did the km is told of the postcard instead, never both
    assert a_quienes(m).count("a") == 1   # the author is told too
    camina(m, "Beto", ultimo - primero)   # the rest of the stage, by somebody else
    assert _lineas_de_chat(m).count("llegada:Progreso") == 1
    assert cuerpos(m).count("¡Llegaron a Progreso! Ganaron su postal.") == 1   # Ana, who already had the town's
    assert cuerpos(m).count("Ganaste 3 postales: Dzibilchaltún, Progreso y Chicxulub.") == 1   # Beto (his km are miles: past Progreso)
    assert sum(c.startswith("¡Llegaron a Progreso! Ya tienen su sello.") for c in cuerpos(m)) == 1   # Carla, with no km: the group's notice
    camina(m, "Carla", 0.5)
    assert _lineas_de_chat(m).count("ciudad:Dzibilchaltún") == 1   # nothing is said twice


def test_a_member_whose_run_is_deleted_takes_the_town_line_off(grupo_con_push):  # noqa: F811
    m = grupo_con_push
    assert m.elegir("", pais=ZONA, version="caminar").status_code == 200
    camina(m, "Ana", 12)
    assert _lineas_de_chat(m) == ["ciudad:Dzibilchaltún"]
    with m.ctx.sesiones() as db:   # the activity is removed (a correction): the line beyond where the group now is goes away
        from web import avisos
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == m.ids["Ana"]))
        from web.modelos import ActividadManual
        db.execute(sa.delete(ActividadManual).where(ActividadManual.usuario_id == m.ids["Ana"]))
        db.commit()
        avisos._ciudades_al_corregir(db, db.get(Usuario, m.ids["Ana"]))
        db.commit()
    assert _lineas_de_chat(m) == []


# ---- «Mientras no estabas» ----
def test_the_return_line_names_the_group_that_advanced_on_a_new_trip(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("", pais=ZONA).status_code == 200
    visita(web_ctx, m.ids["Ana"], date(2026, 11, 20))
    m.dia(25)
    m.corre("Beto", 22, 20.0)
    m.corre("Carla", 23, 3.4)
    m.corre("Beto", 19, 40.0)   # before the trip began: it does not count
    with m.ctx.sesiones() as db:   # her own km are not told to her (her data.json needs a full activity)
        db.add(DatoGarmin(usuario_id=m.ids["Ana"], tipo="actividad", clave="suya", contenido={
            "startTimeLocal": "2026-11-22T07:00:00", "activityType": {"typeKey": "running"}, "distance": 5000.0, "duration": 3000.0}))
        db.commit()
    r = m.cl["Ana"].get("/data.json").json()["ui"]
    assert r["mientras"]["filas"] == ["Los Fieras avanzó 23 km"] and r["mientras"]["href"] == f"#juntos/{m.gid}/viaje"


# ---- blocked people, paused and leaving members, lifetime km ----
def test_a_blocked_person_has_no_name_in_the_new_trip_but_their_km_count(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("", pais=ZONA).status_code == 200
    m.corre("Beto", 21, 4)
    m.corre("Carla", 21, 6)
    m.dia(21)
    assert bloquear(m.cl["Ana"], m.ids["Beto"]).status_code == 200
    visto_por_ana, _ = _trip(m, "Ana")
    visto_por_carla, _ = _trip(m, "Carla")
    assert [x["nombre"] is None for x in visto_por_ana["miembros"] if x["km"] == 4.0] == [True]
    assert [x["nombre"] is None for x in visto_por_carla["miembros"] if x["km"] == 4.0] == [False]
    assert visto_por_ana["etapas"][0]["km_hechos"] == visto_por_carla["etapas"][0]["km_hechos"] == 10.0   # the total stays whole


def test_the_group_total_never_goes_down_with_pause_return_and_leave_on_a_new_trip(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla", "Dani"))
    linea = lambda: m.ver("Ana").json().get("vida")   # noqa: E731
    assert linea() is None   # no trip yet: no line
    assert m.elegir("", pais=ZONA).status_code == 200
    m.corre("Ana", 20, 10.0)
    m.corre("Beto", 20, 6.0)
    m.corre("Carla", 21, 4.0, tipo="walking")   # walking counts too
    m.corre("Dani", 21, 7.0)
    m.dia(21)
    assert linea() == {"total_km": 27.0}
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    m.post("Beto", f"/grupos/{m.gid}/salir")
    assert linea() == {"total_km": 27.0}
    m.dia(22)
    m.corre("Carla", 22, 9.0)   # paused: hidden days
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="0")
    assert linea() == {"total_km": 27.0}
    m.corre("Carla", 23, 3.0)
    assert linea() == {"total_km": 30.0}
    assert _trip(m)[0]["etapas"][0]["km_hechos"] >= 17.0   # who left or paused keeps their km in the stage (the saved, grey ones)


# ---- corrections, edits and late sync of a person's runs ----
def test_a_late_run_counts_once_a_deleted_one_goes_and_one_before_the_trip_never_counts(web_ctx):
    uid, cl = persona(web_ctx, "todos-sync@x.com", encendido=False)
    assert elegir(cl, pais="baja_california").status_code == 200

    def km_hechos():
        with web_ctx.sesiones() as db:
            e = viaje_etapas.estado(db, db.get(Usuario, uid), viaje_de(db, uid), D0)["viajes"][0]
            return next(x for x in e["etapas"] if x["id"] == e["ruta_actual"])["km_hechos"], e["ruta_actual"]
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 10)
        correr(db, uid, D0 - timedelta(days=5), 7)   # before the trip began
    assert km_hechos() == (10.0, "bc_ensenada")
    with web_ctx.sesiones() as db:   # the watch syncs a run of today late
        correr(db, uid, D0, 5)
    for _ in range(2):
        assert km_hechos() == (15.0, "bc_ensenada")   # repeated reads change nothing
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == uid, sa.cast(DatoGarmin.contenido["distance"], sa.Float) == 10000))
        db.commit()
    assert km_hechos() == (5.0, "bc_ensenada")
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 40)   # crosses the first line: the stamp comes once, the rest goes on in the next stage
    revisar(web_ctx, uid)
    revisar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        assert [(s.ruta, s.idas) for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid))] == [("bc_ensenada", 1)]
    assert km_hechos()[1] == "bc_san_quintin"


# ---- the privacy white list ----
def test_the_data_json_of_people_on_new_trips_passes_the_white_list_in_every_state(web_ctx):
    from dashboard import validar
    from test_pantallas_node import Mundo as MundoNode
    from web.modelos import Premio
    m = MundoNode(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto", con_datos=True)
    m.grupo(uid, bid)
    from ayudas import csrf_de
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "camino_santiago", "ruta": "", "version": "caminar"}).status_code == 200
    assert cl.post(f"/api/grupos/{m.gid}/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": ""}).status_code == 200
    for estado in ("empezado", "con km y premio", "meta"):
        if estado == "con km y premio":
            m.corre(uid, 24, 30.0, "w1")
            m.corre(bid, 24, 30.0, "w2")
            with web_ctx.sesiones() as db:
                db.add(Premio(usuario_id=uid, zona="camino_santiago", clave="baile1", fecha=date(2026, 11, 25), avisado=True))
                db.commit()
        if estado == "meta":
            m.corre(uid, 25, 900.0, "w3")
            m.corre(bid, 25, 900.0, "w4")
        for quien in (cl, cb):
            datos = quien.get("/data.json").json()
            assert validar.problemas(datos) == [], (estado, validar.problemas(datos))
