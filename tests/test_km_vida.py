"""V1 «Km de toda la vida» (docs/PLAN_VIAJES_EN_ORDEN.md): the pure rules and the web with the ordered-trips switch."""
import json
from datetime import date, datetime

import sqlalchemy as sa

from dashboard import km_vida as regla
from web import km_vida, viajes_en_orden
from web.modelos import ActividadManual, AvisoOculto, MiembroGrupo, Usuario
from test_web_viaje_grupo import Mundo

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


def test_group_total_counts_each_member_from_their_day_and_hides_with_too_few():
    acts = {1: [(date(2026, 11, 1), "correr", 10.0), (date(2026, 11, 10), "caminar", 5.0)],
            2: [(date(2026, 11, 1), "correr", 100.0), (date(2026, 11, 12), "correr", 20.0)],
            3: [(date(2026, 11, 5), "caminar", 1.0)]}
    desde = {1: date(2026, 11, 1), 2: date(2026, 11, 10), 3: date(2026, 11, 1)}
    assert regla.total_grupo(acts, desde) == {"correr_km": 30.0, "caminar_km": 6.0, "total_km": 36.0, "personas": 3}   # the 100 km are before 2's day
    assert regla.total_grupo(acts, {1: desde[1], 2: desde[2]}) is None   # two: one would subtract their own km and learn the other's
    assert regla.total_grupo({}, {}) is None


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
        assert km_vida.de_grupo(db, usuario, []) is None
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


def test_group_total_only_current_unpaused_members_from_their_own_day(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla", "Dani", "Eva"))
    for quien in m.ids:
        m.corre(quien, 20, 10.0, clave=f"c{quien}")
    m.corre("Beto", 10, 100.0, clave="antes")   # before the group: the group counts from joining
    m.corre("Carla", 21, 4.0, clave="cam", tipo="walking")
    prender(web_ctx, m.ids["Ana"])
    g = m.ver("Ana").json()["vida"]
    assert g == {"correr_km": 50.0, "caminar_km": 4.0, "total_km": 54.0, "personas": 5}   # Beto's 100 km are before 11/19 (joined 11/20 minus one day)
    assert vida(m)["correr_km"] == 10.0   # her own lifetime is her own
    with web_ctx.sesiones() as db:   # Dani pauses sharing: she leaves the count; Beto leaves the group
        db.scalar(sa.select(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Dani"])).pausado = True
        db.delete(db.scalar(sa.select(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"])))
        db.commit()
    assert m.ver("Ana").json()["vida"] == {"correr_km": 30.0, "caminar_km": 4.0, "total_km": 34.0, "personas": 3}
    with web_ctx.sesiones() as db:   # Eva pauses too: Ana and Carla are two, too few to keep numbers private
        db.scalar(sa.select(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Eva"])).pausado = True
        db.commit()
    assert "vida" not in m.ver("Ana").json()


def test_group_member_who_joined_later_counts_from_that_day(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    with web_ctx.sesiones() as db:
        idd = m.nuevo(db, "Dani", unir=False)
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=idd, rol="miembro", unido=datetime(2026, 11, 25, 12, 0)))
        db.commit()
    for quien, dia in (("Ana", 20), ("Dani", 20), ("Dani", 26)):
        m.corre(quien, dia, 10.0)
    prender(web_ctx, m.ids["Ana"])
    assert m.ver("Ana").json()["vida"]["total_km"] == 20.0   # Ana's 10 + Dani's 10 of the 26th; Dani's 20th is before joining
    apagar(web_ctx, m.ids["Ana"])
    assert "vida" not in m.ver("Ana").json()


def test_group_of_two_has_no_line(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.corre("Beto", 20, 50.0)
    prender(web_ctx, m.ids["Ana"])
    assert "vida" not in m.ver("Ana").json()


def test_group_viewer_without_the_switch_sees_no_line(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla"))
    prender(web_ctx, m.ids["Ana"])
    assert "vida" in m.ver("Ana").json() and "vida" not in m.ver("Beto").json()


def test_the_screen_paints_distances_through_u_and_the_texts_exist_in_both_languages():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    js = (root / "site" / "viaje_pasaporte.js").read_text()
    assert "U.cuanto" in js and "U.label()" in js
    for lang in ("es", "en"):
        yaml_text = (root / "i18n" / f"{lang}.yaml").read_text()
        for clave in ("titulo", "mas_que", "sigue", "nueva", "grupo", "ref.camino_frances"):
            assert f"sitio.vida.{clave}:" in yaml_text
        for ref in regla.REFERENCIAS:
            assert f"sitio.vida.ref.{ref['id']}:" in yaml_text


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
VIAJE.pintarGrupo(raiz, { ...d, vida: { total_km: 54.0, correr_km: 50.0, caminar_km: 4.0, personas: 5 } }, {});
console.log(JSON.stringify({ sin, linea: textos(raiz.querySelector(".vida-grupo")).join("|") }));
""")
    assert r["sin"] is False and "vida.grupo" in r["linea"] and '"km":"54"' in r["linea"]
