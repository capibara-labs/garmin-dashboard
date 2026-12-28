"""The animated summary of an ordered trip on the server (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 10). The postcards content is a folder of the tests'."""
import json
from datetime import datetime

import pytest
import sqlalchemy as sa

from dashboard.etapas import stage_km
from postales_ayudas import content
from test_viaje_etapas import D0, correr
from test_web_consultas_escala import con_escucha
from test_web_viaje_grupo import Mundo
from viaje import orden
from web import viaje_estado, viaje_etapas, viaje_grupo, viajes_en_orden
from web.modelos import Bloqueo, Sello, Usuario, ViajeTramo
from ayudas import listo

ZONE = "yucatan_orden"
IDS = orden.stage_ids(ZONE)
TEAM = {s["id"]: s["km"] for s in orden.load(ZONE)["stages"]}
PIECE = orden.pieces(ZONE)[0]   # Mérida -> Progreso -> Izamal -> Chichén Itzá
NINE = ("Ana", "Beto", "Carla", "Dani", "Eva", "Fito", "Gina", "Hugo", "Iris", "Juan")


@pytest.fixture(autouse=True)
def postcards(tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["progreso", "izamal", "chichen_itza"])


def alone(sid, walking=False):
    return stage_km(TEAM[sid], alone=True, walking=walking)


def person(web_ctx, correo="a@x.com", on=True):
    uid, cl = listo(web_ctx, correo, con_plan=False)
    if on:
        with web_ctx.sesiones() as db:
            viajes_en_orden.poner(db, "persona", uid, True)
    return uid, cl


def choose(web_ctx, uid, stage=None, day=D0, version="correr"):
    web_ctx.app.state.reloj = lambda: datetime(day.year, day.month, day.day, 18)
    with web_ctx.sesiones() as db:
        viaje_etapas.elegir(db, db.get(Usuario, uid), ZONE, stage, day, version)


def run(web_ctx, uid, km, day=26, tipo="running", check=True):
    today = D0.replace(day=day)
    web_ctx.app.state.reloj = lambda: datetime(today.year, today.month, today.day, 18)
    with web_ctx.sesiones() as db:
        correr(db, uid, today, km, tipo)
    if check:
        with web_ctx.sesiones() as db:
            viaje_estado.revisar(db, db.get(Usuario, uid), today)


def get(cl, stage=None, gid=None, zone=ZONE):
    url = f"/api/viaje/resumen?pais={zone}" if gid is None else f"/api/grupos/{gid}/viaje/resumen?pais={zone}"
    return cl.get(url + (f"&etapa={stage}" if stage else ""))


def summary(cl, stage=None, gid=None):
    r = get(cl, stage, gid)
    assert r.status_code == 200, r.text
    out = r.json()
    assert abs(sum(s["km"] for s in out["reparto"]) - out["km"]) <= 0.1   # the bar adds up to the km
    assert out["paradas"][0]["km"] == 0 and out["paradas"][-1]["km"] == out["total"]
    assert [s["km"] for s in out["paradas"]] == sorted(s["km"] for s in out["paradas"])
    text = r.text
    assert "@" not in text and "startTime" not in text and "activity" not in text and "usuario" not in text
    return out


# ---- A person ----
def test_start_middle_and_what_the_screen_needs(web_ctx):
    uid, cl = person(web_ctx)
    assert get(cl).status_code == 404   # no trip started
    choose(web_ctx, uid)
    out = summary(cl)
    total = round(sum(alone(s) for s in PIECE), 1)
    assert (out["estado"], out["km"], out["total"], out["antes"], out["grupo"], out["caminar"], out["contar"]) == ("salida", 0, total, None, False, False, False)
    assert out["origen"] == {"nombre": "Mérida"} and out["meta"] == {"nombre": "Chichén Itzá"} and out["escena_salida"] == "salida-merida"
    assert out["escena_llegada"] is None and out["postal"] is None and out["costa"] and out["faltan_meta"] == total
    assert [s["nombre"] for s in out["paradas"] if s["sello"]] == ["Progreso", "Izamal", "Chichén Itzá"]
    assert out["sigue"] == {"nombre": "Progreso", "faltan": round(next(s["km"] for s in out["paradas"] if s["sello"]), 1)}
    assert out["reparto"] == [{"color": 1, "km": 0, "nombre": "Ana"}] and out["resto"] == 0
    assert [c["yo"] for c in out["corredores"]] == [True]
    trip = cl.get("/api/viaje").json()["orden"]["viajes"]
    assert [t["pais"] for t in trip if t.get("resumen")] == [ZONE]
    run(web_ctx, uid, 5, day=26)
    run(web_ctx, uid, 3, day=27)
    out = summary(cl)
    assert (out["estado"], out["km"], out["antes"]) == ("camino", 8, 5)


def test_a_goal_just_reached_tells_the_finished_piece_until_the_first_new_km(web_ctx):
    uid, cl = person(web_ctx)
    choose(web_ctx, uid)
    total = round(sum(alone(s) for s in PIECE), 1)
    for day, stage in zip((26, 27, 28), PIECE):
        run(web_ctx, uid, alone(stage) + 0.01, day=day)
    out = summary(cl)
    assert (out["estado"], out["km"], out["total"], out["sigue"], out["faltan_meta"]) == ("llegada", total, total, None, 0)
    assert out["meta"] == {"nombre": "Chichén Itzá"} and out["escena_llegada"] == "llegada-yu_chichen_itza"
    assert out["postal"] == f"{ZONE}/{PIECE[-1]}/p"
    middle = summary(cl, PIECE[1])   # «Ver el viaje» from the passport ends at that place
    assert (middle["estado"], middle["meta"], middle["total"]) == ("llegada", {"nombre": "Izamal"}, round(alone(PIECE[0]) + alone(PIECE[1]), 1))
    assert middle["escena_llegada"] == "llegada-izamal" and middle["postal"] == f"{ZONE}/{PIECE[1]}/p"
    run(web_ctx, uid, 2, day=29)
    out = summary(cl)
    assert (out["estado"], out["km"], out["origen"]) == ("camino", 2, {"nombre": "Chichén Itzá"})
    assert get(cl, IDS[-1]).status_code == 404 and get(cl, "nope").status_code == 404 and get(cl, zone="nope").status_code == 404


def test_walking_measures_what_was_walked(web_ctx):
    uid, cl = person(web_ctx)
    choose(web_ctx, uid, version="caminar")
    out = summary(cl)
    assert out["caminar"] is True and out["total"] == round(sum(alone(s, walking=True) for s in PIECE), 1)
    run(web_ctx, uid, alone(PIECE[0], walking=True) + 0.05, tipo="walking")
    done = summary(cl, PIECE[0])
    assert done["caminar"] is True and done["total"] == round(alone(PIECE[0], walking=True), 1)


def test_a_repeated_stage_and_a_new_lap(web_ctx):
    uid, cl = person(web_ctx)
    choose(web_ctx, uid)
    run(web_ctx, uid, alone(PIECE[0]) + 0.05)
    choose(web_ctx, uid, PIECE[0], D0.replace(day=27))
    run(web_ctx, uid, 4, day=28)
    out = summary(cl)
    assert (out["estado"], out["km"], out["total"], out["meta"]) == ("camino", 4, round(alone(PIECE[0]), 1), {"nombre": "Progreso"})


def test_the_whole_trip_done_starts_a_new_lap(web_ctx):
    uid, cl = person(web_ctx)
    with web_ctx.sesiones() as db:
        for stage in IDS[:-1]:
            db.add(Sello(usuario_id=uid, pais=ZONE, ruta=stage, clave="p", fecha=D0, idas=1, ultima=D0))
        db.commit()
    choose(web_ctx, uid, IDS[-1])
    run(web_ctx, uid, alone(IDS[-1]) + 0.05)
    out = summary(cl)
    assert out["estado"] == "llegada" and out["meta"] == {"nombre": "Mérida"}
    run(web_ctx, uid, 3, day=27)
    out = summary(cl)
    assert (out["estado"], out["km"], out["origen"]) == ("camino", 3, {"nombre": "Mérida"})


def test_only_with_the_switch_and_a_session_and_nothing_is_written(web_ctx):
    uid, cl = person(web_ctx)
    choose(web_ctx, uid)
    off, off_cl = person(web_ctx, "b@x.com", on=False)
    body = get(off_cl).text
    assert get(off_cl).status_code == 404 and get(off_cl, PIECE[0]).text == body
    assert web_ctx.cliente().get(f"/api/viaje/resumen?pais={ZONE}").status_code == 401
    run(web_ctx, uid, alone(PIECE[0]) + 1, check=False)   # crossed but nobody has looked yet
    writes = []

    def listen(conn, cur, statement, *rest):
        if statement.split()[0].upper() in ("INSERT", "UPDATE", "DELETE"):
            writes.append(statement)

    sa.event.listen(web_ctx.motor, "before_cursor_execute", listen)
    try:
        summary(cl)
    finally:
        sa.event.remove(web_ctx.motor, "before_cursor_execute", listen)
    assert writes == []
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Sello)) == 0


# ---- A group ----
def group(web_ctx, names=NINE[:3]):
    m = Mundo(web_ctx, names)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    return m


def start(m, quien="Ana"):
    r = m.elegir("", quien, pais=ZONE)
    assert r.status_code == 200, r.text


def test_a_group_of_ten_shows_every_colour_and_three_faces(web_ctx):
    m = group(web_ctx, NINE)
    start(m)
    for i, name in enumerate(NINE):
        m.corre(name, 21, i + 1)
    m.dia(21)
    out = summary(m.cl["Ana"], gid=m.gid)
    bar = next(t for t in m.ver("Ana").json()["orden"]["viajes"] if t["pais"] == ZONE)
    assert out["grupo"] is True and (out["estado"], out["km"], out["total"]) == ("camino", 55, round(sum(TEAM[s] for s in PIECE), 1))
    assert [s["nombre"] for s in out["reparto"]] == list(reversed(NINE))   # the most km first, first names only
    assert sorted(s["color"] for s in out["reparto"]) == list(range(1, 11))
    assert [c["color"] for c in out["corredores"]] == [out["reparto"][i]["color"] for i in (9, 0, 1)] and out["resto"] == 7
    assert [c["yo"] for c in out["corredores"]] == [True, False, False] and bar["resumen"] is True


def test_the_blocked_go_with_the_others_and_outsiders_get_the_same_404(web_ctx):
    m = group(web_ctx)
    start(m)
    m.corre("Ana", 21, 10)
    m.corre("Beto", 21, 20)
    m.dia(21)
    with web_ctx.sesiones() as db:
        db.add(Bloqueo(bloqueador_id=m.ids["Ana"], bloqueado_id=m.ids["Beto"]))
        db.commit()
    out = summary(m.cl["Ana"], gid=m.gid)
    assert out["reparto"][-1] == {"color": 0, "km": 20, "nombre": None} and "Beto" not in json.dumps(out, ensure_ascii=False)
    assert out["km"] == 30 and len(out["corredores"]) == 2
    uid, cl = person(web_ctx, "z@x.com")
    r = get(cl, gid=m.gid)
    assert r.status_code == 404 and r.text == get(cl, gid=9999).text == get(cl).text


def test_a_group_arrival_and_the_stage_it_finished(web_ctx):
    m = group(web_ctx)
    start(m)
    assert summary(m.cl["Ana"], gid=m.gid)["estado"] == "salida"
    assert get(m.cl["Ana"], PIECE[0], m.gid).status_code == 404   # not finished
    total = 0
    for day, stage in zip((21, 22, 23), PIECE):
        for name in ("Ana", "Beto", "Carla"):
            m.corre(name, day, TEAM[stage] / 3)
        total += TEAM[stage]
        m.dia(day)
        with web_ctx.sesiones() as db:
            viaje_grupo.revisar(db, m.gid, D0.replace(month=11, day=day))
    out = summary(m.cl["Ana"], gid=m.gid)
    assert (out["estado"], out["meta"]) == ("llegada", {"nombre": "Chichén Itzá"}) and abs(out["total"] - total) < 0.2
    assert out["escena_llegada"] == "llegada-yu_chichen_itza" and out["postal"] == f"{ZONE}/{PIECE[-1]}/g{m.gid}"
    first = summary(m.cl["Beto"], PIECE[0], m.gid)
    assert (first["estado"], first["meta"]) == ("llegada", {"nombre": "Progreso"}) and abs(first["total"] - TEAM[PIECE[0]]) < 0.2
    assert [s["nombre"] for s in first["reparto"]] and len(first["reparto"]) == 3


def test_the_queries_do_not_grow_with_the_group_or_the_stages(web_ctx):
    counts = {}
    for names in (NINE[:2], NINE):
        m = group(web_ctx, tuple(f"{n}{len(names)}" for n in names))
        leader = f"{names[0]}{len(names)}"
        start(m, leader)
        with web_ctx.sesiones() as db:
            assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo))
        early = con_escucha(web_ctx, m.cl[leader], f"/api/grupos/{m.gid}/viaje/resumen?pais={ZONE}")
        for day, stage in zip((21, 22), PIECE):
            for n in names:
                m.corre(f"{n}{len(names)}", day, TEAM[stage] / len(names) + 0.1, clave=f"q{len(names)}-{day}-{n}")
            m.dia(day)
            with web_ctx.sesiones() as db:
                viaje_grupo.revisar(db, m.gid, D0.replace(month=11, day=day))
        m.corre(leader, 23, 1, clave=f"z{len(names)}")
        m.dia(23)
        later = con_escucha(web_ctx, m.cl[leader], f"/api/grupos/{m.gid}/viaje/resumen?pais={ZONE}")
        arrival = con_escucha(web_ctx, m.cl[leader], f"/api/grupos/{m.gid}/viaje/resumen?pais={ZONE}&etapa={PIECE[1]}")
        counts[len(names)] = (early, later, arrival)
        assert len(get(m.cl[leader], PIECE[1], m.gid).content) < 40_000
    assert counts[2] == counts[10], counts
    assert max(counts[10]) <= 25, counts
