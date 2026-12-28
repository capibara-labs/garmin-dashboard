"""The test switch «Diseño nuevo de grupos (prueba)»: off for everybody (not a key, not a query more), the admin's card, and what Python decides
when it is on (`ui.diseno_grupos`, `meta` per group, `aporte` of the trip)."""
import io
import json
import zipfile
from datetime import datetime, timedelta

import sqlalchemy as sa
from sqlalchemy import event

from ayudas import crear, csrf_de, listo, post_grupos
from test_web_viaje_grupo import Mundo
from viaje import orden
from web import diseno_grupos, viajes_en_orden
from web.modelos import ChatMensaje, DatoGarmin, Usuario


def _post(cl, **datos):
    return cl.post("/admin/diseno-grupos", data={"csrf": csrf_de(cl.get("/admin").text), **datos})


def _cuenta_consultas(ctx, hacer):
    """How many SQL statements `hacer()` runs."""
    n = []
    contar = lambda *a: n.append(1)   # noqa: E731
    event.listen(ctx.motor, "before_cursor_execute", contar)
    try:
        hacer()
    finally:
        event.remove(ctx.motor, "before_cursor_execute", contar)
    return len(n)


def test_off_by_default_helper_and_pure_functions(web_ctx):
    a, _ = listo(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, a)
        assert u.diseno_grupos is None and not diseno_grupos.persona_lo_tiene(u) and not diseno_grupos.persona_lo_tiene(None)
        diseno_grupos.poner(db, a, True)
        assert diseno_grupos.persona_lo_tiene(db.get(Usuario, a))
        diseno_grupos.poner(db, a, False)
        assert not diseno_grupos.persona_lo_tiene(db.get(Usuario, a))
        assert diseno_grupos.poner(db, 9999, True) is None
    ahora = datetime(2026, 11, 25, 12)
    assert diseno_grupos.orden_chats([1, 2, 3, 4], {2: ahora, 3: ahora + timedelta(hours=1)}) == [3, 2, 1, 4]   # newest first, silent groups last in order
    assert diseno_grupos.orden_chats([], {}) == []


def test_meta_line_in_both_languages_and_units():
    clasico = {"estado": "en_camino", "ruta": "Bacalar", "total": 178.0}
    assert diseno_grupos.meta_linea(clasico, "es", "km") == "Meta: Bacalar, 178 km"
    assert diseno_grupos.meta_linea(clasico, "en", "mi") == "Goal: Bacalar, 111 mi"
    en_orden = {"estado": "en_camino", "ruta": "Bacalar", "total": 90.0, "orden": {"etapa": {"n": 2, "de": 5}, "meta": {"nombre": "Tulum", "km": 90.0}}}
    assert diseno_grupos.meta_linea(en_orden, "es") == "Etapa 2 de 5 · Meta: Tulum"
    assert diseno_grupos.meta_linea({"estado": "sin_ruta"}, "es") == "" and diseno_grupos.meta_linea(None, "es") == ""


def test_admin_card_turns_on_and_off_and_is_protected(web_ctx):
    _, cl = listo(web_ctx, "pedro@example.com")
    b, cl_b = listo(web_ctx, "b@x.com")
    html = cl.get("/admin").text
    assert "Diseño nuevo de grupos" in html and "Viajes en orden" in html
    assert "prendido para b@x.com" in _post(cl, id=str(b), acceso="1").text
    with web_ctx.sesiones() as db:
        assert diseno_grupos.persona_lo_tiene(db.get(Usuario, b)) and not viajes_en_orden.persona_lo_tiene(db.get(Usuario, b))   # independent
    assert "apagado para b@x.com" in _post(cl, id=str(b), acceso="0").text
    csrf_b = csrf_de(cl_b.get("/privacidad/mis-datos").text)
    assert cl_b.post("/admin/diseno-grupos", data={"csrf": csrf_b, "id": str(b), "acceso": "1"}).status_code == 404   # not the admin
    assert cl.post("/admin/diseno-grupos", data={"id": str(b), "acceso": "1"}).status_code == 403   # no CSRF
    for datos in ({"id": "9999", "acceso": "1"}, {"id": "x", "acceso": "1"}, {"id": str(b), "acceso": "2"}):
        assert _post(cl, **datos).status_code == 404


def test_export_and_deletion_still_work(web_ctx):
    _, cl = listo(web_ctx, "pedro@example.com")
    b, cl_b = listo(web_ctx, "b@x.com")
    _post(cl, id=str(b), acceso="1")
    z = zipfile.ZipFile(io.BytesIO(cl_b.get("/privacidad/mis-datos/descargar").content))
    assert json.loads(z.read("cuenta.json"))["diseno_grupos_prueba"] is True
    from web import cuenta
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, b))
        assert db.get(Usuario, b) is None


def _corre(m, quien, dia, km):
    """A run with its duration (data.json needs it; `Mundo.corre` only feeds the trip)."""
    with m.ctx.sesiones() as db:
        n = db.scalar(sa.select(sa.func.count()).select_from(DatoGarmin))
        db.add(DatoGarmin(usuario_id=m.ids[quien], tipo="actividad", clave=f"d{n}", contenido={
            "startTimeLocal": f"2026-11-{dia:02d}T07:00:00", "activityType": {"typeKey": "running"}, "distance": km * 1000, "duration": 1800}))
        db.commit()


def _grupo_con_chat(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    assert m.elegir("progreso").status_code == 200
    _corre(m, "Ana", 21, 10.0)
    _corre(m, "Beto", 21, 4.0)
    m.dia(21)
    return m


def test_off_adds_no_key_and_no_query(web_ctx):
    m = _grupo_con_chat(web_ctx)
    ana = m.cl["Ana"]
    datos = ana.get("/data.json").json()
    assert "diseno_grupos" not in datos["ui"] and all("meta" not in x for x in datos["ui"]["sencillo"]["viajes"]) and "chats" not in datos["ui"]["sencillo"]
    assert "aporte" not in m.ver().json()
    antes = _cuenta_consultas(web_ctx, lambda: m.ver())
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    prendido = _cuenta_consultas(web_ctx, lambda: m.ver())
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], False)
    assert _cuenta_consultas(web_ctx, lambda: m.ver()) == antes   # off again: the same work as before
    assert prendido >= antes
    assert "aporte" not in m.ver().json() and "diseno_grupos" not in ana.get("/data.json").json()["ui"]


def test_on_gives_chat_order_goal_line_and_the_bar_of_a_classic_route(web_ctx):
    m = _grupo_con_chat(web_ctx)
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    ana = m.cl["Ana"]
    assert post_grupos(m.cl["Beto"], f"/api/grupos/{m.gid}/chat", texto="Hola").status_code == 200
    ui = ana.get("/data.json").json()["ui"]
    assert ui["diseno_grupos"] == {"chats": [m.gid], "amigos": 0, "pedidos": 0, "invitaciones": 0} and "chats" not in ui["sencillo"]
    grupo = next(x for x in ui["sencillo"]["viajes"] if x.get("grupo_id") == m.gid)
    assert grupo["meta"].startswith("Meta: ") and grupo["meta"].endswith(" km")
    a = m.ver().json()["aporte"]
    assert [p["nombre"] for p in a["personas"]] == ["Ana P", "Beto P", "Carla P"] and [p["km"] for p in a["personas"]] == [10.0, 4.0, 0.0]
    assert [p["puesto"] for p in a["personas"]] == [1, 2, 3] and a["personas"][0]["yo"] is True and len({p["color"] for p in a["personas"]}) == 3
    assert a["otros"]["km"] == 0.0 and abs(a["km"] - 14.0) < 0.1 and a["total"] > a["km"] and 0 < a["pct"] < 100
    # the same colours and km the map page paints (nothing new decided here)
    cuerpo = m.ver().json()
    assert a["personas"] == cuerpo["personas"] and a["otros"] == cuerpo["otros"]


def test_a_member_who_left_goes_to_others_and_a_paused_one_too(web_ctx):
    m = _grupo_con_chat(web_ctx)
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    assert post_grupos(m.cl["Beto"], f"/grupos/{m.gid}/pausar", pausado="1").status_code in (200, 303)
    a = m.ver().json()["aporte"]
    assert [p["nombre"] for p in a["personas"]] == ["Ana P", "Carla P"] and a["otros"]["km"] > 0   # Beto's 4 km stay in the total, in gray


def test_ordered_group_trip_has_a_bar_per_milestone_with_the_same_colours(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
        diseno_grupos.poner(db, m.ids["Ana"], True)
    etapa = orden.stage_ids("yucatan_orden")[0]
    assert m.elegir(etapa, pais="yucatan_orden").status_code == 200
    m.corre("Ana", 21, 6.0)
    m.corre("Beto", 21, 2.0)
    m.dia(21)
    cuerpo = m.ver().json()
    a = cuerpo["aporte"]
    est = next(x for x in cuerpo["orden"]["viajes"] if x["pais"] == "yucatan_orden")
    largo = est["piezas"][est["pieza_actual"]]["km"]
    assert [p["nombre"] for p in a["personas"]] == ["Ana P", "Beto P"] and abs(a["total"] - largo) < 0.2 and a["personas"][0]["km"] > a["personas"][1]["km"] > 0
    assert a["personas"][0]["color"] != a["personas"][1]["color"] and abs(a["km"] - 8.0) < 0.2
    with web_ctx.sesiones() as db:   # off: nothing
        diseno_grupos.poner(db, m.ids["Ana"], False)
    assert "aporte" not in m.ver().json()


def test_chat_order_follows_the_newest_message_across_groups(web_ctx):
    a, cl = listo(web_ctx, "a@x.com")
    g1, g2 = crear(cl, "Uno"), crear(cl, "Dos")
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, a, True)
        db.add_all([ChatMensaje(grupo_id=g1, autor_id=a, texto="x", creado=datetime(2026, 11, 1)), ChatMensaje(grupo_id=g2, autor_id=a, texto="y", creado=datetime(2026, 11, 2))])
        db.commit()
    assert cl.get("/data.json").json()["ui"]["diseno_grupos"]["chats"] == [g2, g1]
    assert sa  # (sa imported for the ordered tests above)


def test_a_solo_trip_gets_the_same_goal_line_as_a_group_one_and_only_with_the_switch_on(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    cl = m.cl["Ana"]
    r = cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "yucatan", "ruta": "progreso"})
    assert r.status_code == 200, r.text
    personal = lambda: next(x for x in cl.get("/data.json").json()["ui"]["sencillo"]["viajes"] if x["tipo"] == "personal")
    assert "meta" not in personal()
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    assert personal()["meta"].startswith("Meta: ") and personal()["meta"].endswith(" km")
