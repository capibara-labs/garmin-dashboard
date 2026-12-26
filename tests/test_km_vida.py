"""V1 «Km de toda la vida» (docs/PLAN_VIAJES_EN_ORDEN.md): the pure rules and the web with the ordered-trips switch."""
import json
import re
from datetime import date
from pathlib import Path

import sqlalchemy as sa

from dashboard import km_vida as regla
from web import km_vida, viaje_grupo, viajes_en_orden
from web.modelos import ActividadManual, AvisoOculto, Usuario
from test_web_viaje_grupo import Mundo

SITE = Path(__file__).resolve().parent.parent / "site"

D = date(2026, 11, 1)


# ---- pure rules ----
def test_totals_keep_running_and_walking_apart_and_empty_is_zero():
    assert regla.totales([]) == (0.0, 0.0)
    assert regla.totales([(D, "correr", 10.04), (D, "caminar", 3.0), (D, "correr", 5.0)]) == (15.0, 3.0)
    assert regla.totales([(D, "caminar", 7.5)]) == (0.0, 7.5)   # walking only


def test_comparison_picks_the_largest_passed_and_the_distance_to_the_next():
    assert regla.comparacion(0) == {"paso": None, "sigue": {"id": "maraton", "km": 42.195, "faltan": 42.2}}
    c = regla.comparacion(800)
    assert c["paso"]["id"] == "camino_frances" and c["sigue"]["id"] == "peninsula_baja" and c["sigue"]["faltan"] == 447.0
    assert regla.comparacion(780)["paso"]["id"] == "camino_frances"   # exactly the distance: already passed
    ultimo = regla.comparacion(30000)
    assert ultimo["paso"]["id"] == "gran_muralla" and ultimo["sigue"] is None


def test_the_table_is_ascending_cited_and_never_about_going_around_the_earth():
    kms = [r["km"] for r in regla.REFERENCIAS]
    assert kms == sorted(kms) and len(set(kms)) == len(kms)
    assert all(r["fuente"].startswith(("World", "National", "Camino", "Baja", "Appalachian", "U.S.", "Pacific", "Trans", "Great")) and "http" in r["fuente"]
               for r in regla.REFERENCIAS)
    assert max(kms) < 40000   # the Earth is about 40,075 km around: nothing near it
    assert not [r for r in regla.REFERENCIAS if "mundo" in r["id"] or "tierra" in r["id"] or "earth" in r["id"]]


def test_badges_and_the_single_notice_naming_the_highest():
    assert [regla.insignia_lograda(k) for k in (0, 499.9, 500, 1000, 2499, 2500, 9999)] == [0, 0, 500, 1000, 1000, 2500, 5000]
    assert regla.nueva_insignia(3000, 0) == 2500   # several passed the first time: one notice, the highest
    assert regla.nueva_insignia(3000, 2500) == 0   # already announced
    assert regla.nueva_insignia(5100, 2500) == 5000
    assert regla.nueva_insignia(100, 0) == 0
    assert [i["lograda"] for i in regla.insignias(1000)] == [True, True, False, False]


def test_group_total_is_the_sum_of_the_tramos_and_none_without_any():
    assert regla.total_grupo([10.04, 5.0, 0.0]) == 15.0
    assert regla.total_grupo([]) is None
    assert not hasattr(regla, "GRUPO_MINIMO") and not hasattr(regla, "desde_de_miembro")


# ---- web ----
def prender(ctx, uid):
    with ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)


def apagar(ctx, uid):
    with ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, False)


def vida(m, quien="Ana"):
    return m.cl[quien].get("/api/viaje").json().get("vida")


def aviso(ctx, uid):
    with ctx.sesiones() as db:
        fila = db.get(AvisoOculto, (uid, "km_vida"))
        return fila.huella if fila else None


def test_switch_off_nothing_is_read_or_saved(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    m.corre("Ana", 10, 600)
    assert vida(m) is None
    assert m.ver("Ana").json().get("vida") is None
    assert aviso(web_ctx, m.ids["Ana"]) is None
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, m.ids["Ana"])
        asked = []
        sa.event.listen(db.get_bind(), "before_cursor_execute", lambda *a: asked.append(1))
        assert km_vida.de_persona(db, usuario) is None
        assert km_vida.de_grupo(usuario, None) is None
    assert asked == []   # no extra query at all


def test_person_block_run_walk_apart_duplicates_once_and_comparison(web_ctx):
    m = Mundo(web_ctx)
    uid = m.ids["Ana"]
    m.corre("Ana", 3, 600.0, clave="r1")
    m.corre("Ana", 4, 200.0, clave="w1", tipo="walking")
    m.corre("Ana", 5, 5.0, clave="otra", tipo="cycling")   # not running or walking: never counts
    with web_ctx.sesiones() as db:   # the same walk typed by hand (same day, same kind, 2 % apart), and a different one
        db.add(ActividadManual(usuario_id=uid, fecha=date(2026, 11, 4), tipo="caminar", distancia_m=204000, duracion_s=3600))
        db.add(ActividadManual(usuario_id=uid, fecha=date(2026, 11, 6), tipo="correr", distancia_m=10000, duracion_s=3000))
        db.add(ActividadManual(usuario_id=uid, fecha=date(2026, 11, 7), tipo="correr", distancia_m=99000, duracion_s=3000, oculta=True))
        db.commit()
    prender(web_ctx, uid)
    v = vida(m)
    assert (v["correr_km"], v["caminar_km"], v["total_km"]) == (610.0, 200.0, 810.0)
    assert v["paso"]["id"] == "camino_frances" and v["sigue"]["id"] == "peninsula_baja" and v["sigue"]["faltan"] == 437.0
    assert v["nueva"] == 500 and [i["lograda"] for i in v["insignias"]] == [True, False, False, False]
    assert set(v) == {"correr_km", "caminar_km", "total_km", "paso", "sigue", "insignias", "nueva"}


def test_walking_only_and_no_activity(web_ctx):
    m = Mundo(web_ctx)
    prender(web_ctx, m.ids["Ana"])
    v = vida(m)
    assert (v["correr_km"], v["caminar_km"], v["total_km"], v["paso"]) == (0.0, 0.0, 0.0, None) and "nueva" not in v
    m.corre("Ana", 3, 20.0, clave="w", tipo="hiking")
    v = vida(m)
    assert (v["correr_km"], v["caminar_km"]) == (0.0, 20.0) and v["sigue"]["id"] == "maraton"


def test_badge_announced_once_the_highest_and_switch_off_on_repeats_nothing(web_ctx):
    m = Mundo(web_ctx)
    uid = m.ids["Ana"]
    m.corre("Ana", 3, 3000.0, clave="grande")
    prender(web_ctx, uid)
    assert vida(m)["nueva"] == 2500 and aviso(web_ctx, uid) == "2500"
    assert "nueva" not in vida(m)
    apagar(web_ctx, uid)
    assert vida(m) is None
    prender(web_ctx, uid)
    assert "nueva" not in vida(m)   # on again: nothing repeats
    m.corre("Ana", 5, 2100.0, clave="mas")
    assert vida(m)["nueva"] == 5000
    assert "nueva" not in vida(m)


def test_queries_added_for_a_person(web_ctx):
    m = Mundo(web_ctx)
    m.corre("Ana", 3, 10.0)
    prender(web_ctx, m.ids["Ana"])
    with web_ctx.sesiones() as db:
        usuario = db.get(Usuario, m.ids["Ana"])
        asked = []
        sa.event.listen(db.get_bind(), "before_cursor_execute", lambda *a: asked.append(a[2]))
        km_vida.de_persona(db, usuario)
    assert len(asked) == 3   # Garmin + by hand + the announced badge (nothing to write below 500 km)


def linea(m, quien="Ana"):
    return m.ver(quien).json().get("vida")


def test_group_total_never_goes_down_with_pause_return_and_leave(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla", "Dani"))
    prender(web_ctx, m.ids["Ana"])
    assert linea(m) is None   # no trip yet: no line
    m.elegir("progreso")
    m.corre("Ana", 20, 10.0)
    m.corre("Beto", 20, 6.0)
    m.corre("Carla", 21, 4.0, tipo="walking")   # walking counts too
    m.corre("Dani", 21, 7.0)
    m.dia(21)
    assert linea(m) == {"total_km": 27.0}
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    m.post("Beto", f"/grupos/{m.gid}/salir")
    assert linea(m) == {"total_km": 27.0}   # who paused or left stays in what the group added
    m.dia(22)
    m.corre("Carla", 22, 9.0)   # paused: hidden days
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="0")
    assert linea(m) == {"total_km": 27.0}   # coming back does not bring the hidden days
    m.corre("Carla", 23, 3.0)
    assert linea(m) == {"total_km": 30.0}


def test_group_total_with_a_member_who_joins_later_and_a_changed_route(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    prender(web_ctx, m.ids["Ana"])
    m.elegir("progreso")
    m.corre("Ana", 20, 8.0)
    m.dia(21)
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Dani", unir=False)
        db.commit()
    m.corre("Dani", 20, 50.0)   # before joining: not the group's
    m.post("Ana", f"/grupos/{m.gid}/pausar", pausado="0")   # a harmless call: nothing changes
    assert linea(m)["total_km"] == 8.0
    r = m.elegir("izamal")   # the route changes: what was done stays added, nothing is counted twice
    assert r.status_code == 200 and linea(m)["total_km"] >= 8.0 - 1e-6
    ruta = m.ver().json()["ruta"]["id"]
    m.post("Ana", f"/grupos/{m.gid}/viaje/abandonar", ruta=ruta)
    assert linea(m)["total_km"] >= 8.0 - 1e-6   # abandoned: the km are fixed and kept


def test_group_total_two_laps_old_and_ordered_routes(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    prender(web_ctx, m.ids["Ana"])
    m.elegir("progreso")
    largo = viaje_grupo.km_del_viaje("yucatan", "progreso", 3)
    m.corre("Ana", 21, largo + 3.0)
    m.dia(21)
    with web_ctx.sesiones() as db:
        viaje_grupo.revisar(db, m.gid, date(2026, 11, 21))
        db.commit()
    primera = linea(m)["total_km"]
    assert primera >= largo   # a finished lap is still in the total
    m.dia(22)
    m.elegir("progreso", sentido="regreso")
    m.corre("Beto", 22, 5.0)
    assert linea(m)["total_km"] >= primera + 5.0 - 1e-6   # a second lap adds on top
    antes = linea(m)["total_km"]
    with web_ctx.sesiones() as db:   # the group goes ordered: old km stay, stages add
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert linea(m)["total_km"] == antes
    apagar(web_ctx, m.ids["Ana"])
    assert linea(m) is None   # switch off: no line


def test_group_viewer_without_the_switch_sees_no_line(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    m.elegir("progreso")
    m.corre("Ana", 20, 5.0)
    prender(web_ctx, m.ids["Ana"])
    assert linea(m) == {"total_km": 5.0} and linea(m, "Beto") is None


# ---- the screen (node, minimal DOM): distances through U, the block collapsed, notice once, group line ----
from test_sitio_arte import con_node   # noqa: E402
from test_sitio_viaje import _pantalla   # noqa: E402

VIDA = {"correr_km": 600.0, "caminar_km": 200.0, "total_km": 800.0, "paso": {"id": "camino_frances", "km": 780.0},
        "sigue": {"id": "peninsula_baja", "km": 1247.0, "faltan": 447.0}, "nueva": 500,
        "insignias": [{"km": 500, "lograda": True}, {"km": 1000, "lograda": False}, {"km": 2500, "lograda": False}, {"km": 5000, "lograda": False}]}
PINTA = """
T = (k, v) => k.replace("sitio.", "") + (v ? JSON.stringify(v) : "");
globalThis.datos = { ui: { distancia: UNIDAD } };
const textos = (n) => [n.texto || "", ...(n.hijos || []).flatMap(textos)];
const vida = (n) => n.querySelector(".vida-card");
"""


@con_node
def test_the_block_is_collapsed_and_paints_miles_and_km():
    for unidad, esperado in (("km", "800"), ("mi", "497")):
        r = _pantalla(PINTA.replace("UNIDAD", f'"{unidad}"') + """
VIAJE.pintar(raiz, { ...d, vida: %s }, {});
const tarjeta = vida(raiz);
const resumen = tarjeta.querySelector("details");
console.log(JSON.stringify({ hay: !!tarjeta, abierto: !!resumen.attrs.open, texto: textos(tarjeta).join("|"),
  aviso: !!tarjeta.querySelector(".vida-nueva") }));
""" % json.dumps(VIDA))
        assert r["hay"] and not r["abierto"] and r["aviso"]
        assert esperado in r["texto"] and f'"u":"{unidad}"' in r["texto"]
        assert "camino_frances" in r["texto"] and "peninsula_baja" in r["texto"]


@con_node
def test_no_block_without_vida_and_the_group_line():
    r = _pantalla(PINTA.replace("UNIDAD", '"km"') + """
VIAJE.pintar(raiz, d, {});
const sin = !!vida(raiz);
VIAJE.pintarGrupo(raiz, { ...d, vida: { total_km: 54.0 } }, {});
console.log(JSON.stringify({ sin, linea: textos(raiz.querySelector(".vida-grupo")).join("|") }));
""")
    assert r["sin"] is False and "vida.grupo" in r["linea"] and '"km":"54"' in r["linea"]


@con_node
def test_the_card_has_no_line_above_its_title_and_no_extra_room_around_the_row():
    r = _pantalla(PINTA.replace("UNIDAD", '"km"') + """
VIAJE.pintar(raiz, { ...d, vida: %s }, {});
console.log(JSON.stringify({ cls: vida(raiz).querySelector("details").attrs.class }));
""" % json.dumps(VIDA))
    assert "vida-d" in r["cls"]
    css = (SITE / "viaje.css").read_text(encoding="utf-8")
    assert re.search(r"\.vida-card \.desplegable\.vida-d \{ border-top: 0; \}", css)   # the stray divider
    assert re.search(r"\.vida-card \{ padding: 0 var\(--space-16\); \}", css)   # the row is 44 px by itself: no empty band above and below
