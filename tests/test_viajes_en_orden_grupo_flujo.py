"""Y1 (docs/PLAN_VIAJES_EN_ORDEN.md): the whole life of a group of four through the three ordered trips, with the real web: a group that finished old routes
and has one half done is switched on, finishes the old route, goes on with the right stage, finishes a stage and a goal; prizes and notices come once;
switched off and on again nothing is lost or repeated. Also a person switched on inside a group switched off, and the reverse."""
from datetime import date, timedelta

import pytest
import sqlalchemy as sa

from viaje import orden
from web import premios, viaje_grupo, viaje_llegada, viajes_en_orden
from web.modelos import ChatMensaje, Premio, Sello, Usuario, Viaje
from test_web_viaje_grupo import Mundo

NOMBRES = ("Ana", "Beto", "Carla", "Dani")
# zone, the zone it replaces, the two old routes the group did (the first finished, the second half done)
CASOS = [
    ("camino_santiago", "camino_primitivo", "salas", "pola_allande"),
    ("yucatan_orden", "yucatan", "progreso", "izamal"),
    ("holanda_orden", "holanda", "keukenhof", "kinderdijk"),
]


def que_da(zona, *rutas):
    """The stages (in trip order) the old routes reach, by their last stop: what the group of the old trip already did."""
    fines = orden.old_route_ends(zona)
    alcanzadas = set(orden.backfill_stages(zona, {fines[r] for r in rutas}))
    return [s for s in orden.stage_ids(zona) if s in alcanzadas]


def km_de(pais, ruta):
    """The km the group of four has to do on an old route (per person x 4)."""
    return viaje_grupo.km_del_viaje(pais, ruta, len(NOMBRES))


def sellos_del_grupo(m, zona=None):
    with m.ctx.sesiones() as db:
        filas = db.scalars(sa.select(Sello).where(Sello.clave == f"g{m.gid}", *([Sello.pais == zona] if zona else []))).all()
        return sorted((db.get(Usuario, s.usuario_id).nombre, s.pais, s.ruta, s.idas) for s in filas)


def premios_de(m, zona):
    with m.ctx.sesiones() as db:
        return sorted((p.usuario_id, p.clave) for p in db.scalars(sa.select(Premio).where(Premio.zona == zona)))


def revisar_todos(m, dia):
    with m.ctx.sesiones() as db:
        viaje_grupo.revisar(db, m.gid, dia)
        for uid in m.ids.values():
            premios.revisar(db, uid, dia)
        db.commit()


def el_viaje(m):
    with m.ctx.sesiones() as db:
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        return (v.pais, v.ruta) if v else None


def estado_orden(m, zona, quien="Ana"):
    return next(x for x in m.ver(quien).json()["orden"]["viajes"] if x["pais"] == zona)


def llegada_de(m, quien, dia):
    with m.ctx.sesiones() as db:
        return viaje_llegada.de(db, m.ids[quien], f"g{m.gid}", dia)


def lineas(m):
    with m.ctx.sesiones() as db:
        return sorted((str(x) for x in db.scalars(sa.select(ChatMensaje.texto).where(ChatMensaje.grupo_id == m.gid))))


@pytest.mark.parametrize("zona,vieja,r1,r2", CASOS)
def test_a_group_with_old_routes_switched_on_finishes_the_old_one_goes_on_in_order_and_loses_nothing(web_ctx, zona, vieja, r1, r2):
    m = Mundo(web_ctx, nombres=NOMBRES)
    hechas = que_da(zona, r1, r2)
    # ---- before: the group of today (switch off): one route finished, the next one half done ----
    assert m.elegir(r1, pais=vieja).status_code == 200
    m.corre("Ana", 21, km_de(vieja, r1) + 5)
    m.dia(21)
    revisar_todos(m, date(2026, 11, 21))
    assert [x[2] for x in sellos_del_grupo(m, vieja)] == [r1] * 4
    assert m.elegir(r2, pais=vieja).status_code == 200
    m.corre("Beto", 22, km_de(vieja, r2) / 2)
    m.dia(22)
    revisar_todos(m, date(2026, 11, 22))
    assert el_viaje(m) == (vieja, r2) and "orden" not in m.ver().json()
    antes = {"premios": premios_de(m, zona), "sellos": sellos_del_grupo(m, vieja)}
    # ---- switched on: the old route goes on as it was, and what the group did already counts in the new trip ----
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    cuerpo = m.ver().json()
    assert cuerpo["estado"] == "en_camino" and cuerpo["ruta"]["id"] == r2 and el_viaje(m) == (vieja, r2)
    nuevo = estado_orden(m, zona)
    assert nuevo["activo"] is False and [e["id"] for e in nuevo["etapas"] if e["hecha"]] == que_da(zona, r1)   # only what the finished route reached
    # ---- the group finishes the old route (old rules); it is one arrival, with its notice once ----
    m.corre("Carla", 23, km_de(vieja, r2))
    m.dia(23)
    for _ in range(2):   # twice: nothing is written again
        revisar_todos(m, date(2026, 11, 23))
    assert sorted(x[2] for x in sellos_del_grupo(m, vieja)) == sorted([r1] * 4 + [r2] * 4) and el_viaje(m) == (vieja, None)
    primera = llegada_de(m, "Ana", date(2026, 11, 23))
    assert primera["ruta_id"] == r2 and primera == llegada_de(m, "Ana", date(2026, 11, 23))   # the same notice, the same id
    assert [e["id"] for e in estado_orden(m, zona)["etapas"] if e["hecha"]] == hechas   # what the second route reached comes along
    # ---- nobody chooses: after the wait the group goes on in order, on the first stage not done ----
    siguiente = next(s for s in orden.stage_ids(zona) if s not in hechas)
    with web_ctx.sesiones() as db:
        assert viaje_grupo.auto_iniciar(db, m.gid, date(2026, 11, 23) + timedelta(days=4)) is True
        assert viaje_grupo.auto_iniciar(db, m.gid, date(2026, 11, 23) + timedelta(days=4)) is False   # once
    assert el_viaje(m) == (zona, siguiente)
    assert sorted(x[2] for x in sellos_del_grupo(m, vieja)) == sorted([r1] * 4 + [r2] * 4)   # the old stamps are never touched
    # ---- finish stages until a goal is done; each stage gives its stamp to who ran, once ----
    dia = 28   # (all the stages in one day: November has no more days; the km that pass a finish line open the next stage)
    meta, pasos = False, 0
    while not meta:
        etapa = el_viaje(m)[1]
        equipo = next(s["km"] for s in orden.load(zona)["stages"] if s["id"] == etapa)
        meta = next(s["goal"] for s in orden.load(zona)["stages"] if s["id"] == etapa)
        for quien in NOMBRES:
            m.corre(quien, dia, equipo / len(NOMBRES) + 1)
        m.dia(dia)
        revisar_todos(m, date(2026, 11, dia))
        revisar_todos(m, date(2026, 11, dia))
        nombres = [x for x in sellos_del_grupo(m, zona) if x[2] == etapa]
        assert len(nombres) == len(NOMBRES) and {x[3] for x in nombres} == {1}, (etapa, nombres)
        pasos += 1
        assert pasos < 12
        if not meta:   # on the next stage by itself
            assert el_viaje(m)[1] == orden.stage_ids(zona)[orden.stage_ids(zona).index(etapa) + 1]
    llegada = llegada_de(m, "Ana", date(2026, 11, dia))
    assert llegada["ruta_id"] == etapa and llegada["meta"] is True and llegada["escena"] == "llegada-" + next(
        s["scene"] for s in orden.load(zona)["stages"] if s["id"] == etapa)
    ganados = premios_de(m, zona)
    assert len(ganados) == len(set(ganados)) and all(p[0] in m.ids.values() for p in ganados)
    for _ in range(2):
        revisar_todos(m, date(2026, 11, dia))
    assert premios_de(m, zona) == ganados   # no prize twice
    # ---- off and on again loses nothing and repeats nothing ----
    marcas = (sellos_del_grupo(m), premios_de(m, zona), lineas(m))
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, False)
    assert "orden" not in m.ver().json() and [x for x in sellos_del_grupo(m, vieja) if x[2] == r1] == [x for x in antes["sellos"] if x[2] == r1]
    assert len(sellos_del_grupo(m, vieja)) == 8   # the stamps of the old trip are still there
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    revisar_todos(m, date(2026, 11, dia))
    revisar_todos(m, date(2026, 11, dia))
    assert (sellos_del_grupo(m), premios_de(m, zona), lineas(m)) == marcas
    assert set(hechas) <= {e["id"] for e in estado_orden(m, zona)["etapas"] if e["hecha"]}


@pytest.mark.parametrize("zona,vieja,r1,r2", CASOS)
def test_a_person_with_the_switch_on_in_a_group_with_it_off_and_the_reverse(web_ctx, zona, vieja, r1, r2):
    m = Mundo(web_ctx, nombres=NOMBRES)
    hechas = que_da(zona, r1)
    assert m.elegir(r1, pais=vieja).status_code == 200
    m.corre("Ana", 21, km_de(vieja, r1) + 5)
    m.dia(21)
    revisar_todos(m, date(2026, 11, 21))
    # Ana (switch on) in the group with it off: she sees the new trip with the stamp she won in the group; the group keeps the old trip
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids["Ana"], True)
    persona = m.cl["Ana"].get("/api/viaje").json()["orden"]["viajes"]
    assert [e["id"] for e in next(x for x in persona if x["pais"] == zona)["etapas"] if e["hecha"]] == hechas
    assert "orden" not in m.ver("Ana").json() and "orden" not in m.ver("Beto").json() and el_viaje(m) == (vieja, None)
    assert "orden" not in m.cl["Beto"].get("/api/viaje").json()
    # the reverse: the group on and Beto (switch off): the group's trip is the new one, he does not see it nor lose his stamp
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
        viajes_en_orden.poner(db, "persona", m.ids["Ana"], False)
    assert "orden" in m.ver("Beto").json()
    assert m.elegir("", pais=zona).status_code == 200
    m.corre("Beto", 22, km_de(vieja, r1))
    m.dia(22)
    revisar_todos(m, date(2026, 11, 22))
    assert "orden" not in m.cl["Beto"].get("/api/viaje").json()
    assert [x[2] for x in sellos_del_grupo(m, vieja)] == [r1] * 4
    assert any(x[1] == zona for x in sellos_del_grupo(m)) and all(x[1] in (vieja, zona) for x in sellos_del_grupo(m))
