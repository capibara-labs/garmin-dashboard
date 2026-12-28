"""C1 small fixes found in Baja (docs/PLAN_VIAJES_EN_ORDEN.md): the stamp panel's «Así ibas» shows that day's outfit, «N de N km» never before arriving,
the head of the runner on the small map, and the runner of the Hoy celebration with its clothes."""
from datetime import timedelta


from web.modelos import Premio, Sello
from test_camino_orden_viaje import CAMINO, persona
from test_viaje_etapas import D0
from test_sitio_celebra_hoy import _node, con_node


def sello(db, uid, ruta, dias):
    db.add(Sello(usuario_id=uid, pais=CAMINO, ruta=ruta, clave="p", fecha=D0 - timedelta(days=dias), idas=1, ultima=D0 - timedelta(days=dias)))


def test_the_stamp_panel_shows_the_outfit_of_the_day_of_the_stamp_not_todays(web_ctx):
    uid, cl = persona(web_ctx, "c1k@x.com")
    with web_ctx.sesiones() as db:
        sello(db, uid, "cp_salas", 10)
        sello(db, uid, "cp_tineo", 2)
        db.add(Premio(usuario_id=uid, zona=CAMINO, clave="botas", fecha=D0 - timedelta(days=2), avisado=True))
        db.commit()
    hoja = next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == CAMINO)
    por = {s["ruta"]: s for s in hoja["sellos"] if s["hecho"]}
    assert por["cp_salas"]["monito"].get("viste", []) == [] and por["cp_tineo"]["monito"]["viste"] == ["botas"]   # 10 days ago she had no boots yet


@con_node
def test_the_km_done_never_say_the_full_total_before_arriving_node():
    r = _node("""
console.log(JSON.stringify([U.avance(159.7, 160), U.avance(160, 160), U.avance(159.97, 160), U.avance(9.96, 10), U.avance(9.99, 10),
  U.avance(40.2, 160), U.avance(0, 160), U.avance(200, 160), U.avance(99.6, 100), U.avance(5.04, 5.04)]));
""")
    assert r == ["159", "160", "159", "9.9", "9.9", "40", "0", "200", "99", "5"]


@con_node
def test_done_and_left_of_a_trip_add_up_to_the_total_on_screen_node():
    r = _node("""
console.log(JSON.stringify([U.restante(26.5, 50), U.restante(23.5, 50), U.restante(0, 50), U.restante(50, 50), U.restante(159.7, 160),
  U.restante(4.04, 9.4), U.restante(100, 100)]));
""")
    assert r == ["23", "26", "50", "0", "1", "5.4", "0"]   # 27 of 50 → 23 left; 24 of 50 → 26; never the full total before arriving


def test_the_small_map_leaves_room_for_the_head_of_the_runner(web_ctx):
    from test_viaje_orden_pantalla import persona_en_baja, abrir
    m, cl = persona_en_baja(web_ctx)
    out = abrir(m, cl, "#viaje/mio", """
const big = MAPA_GRANDE.ultimo;   // the piece map lives in Tu viaje and in the group screen: one is put on this page to look at it
const made = MAPA_GRANDE.pieza(big.trip, big.trip.pieza_actual, { ...big.ops, estado: {} });
document.querySelector(".vo-card").append(made.box);
if (!made.built) made.build();   // the shim's IntersectionObserver never fires
const piece = made;
const runner = piece.built.built.planner.taken.find((t) => t.kind === "runner");
return { top: runner.box[1], height: runner.box[3] - runner.box[1] };
""")
    assert out["top"] >= 0 and out["height"] > 20, out   # the runner (its head too) never reaches the top edge of the piece map


def test_the_celebration_runner_on_hoy_has_its_clothes_in_an_ordered_trip(web_ctx):
    """`ui.viaje.viste` feeds the runner of the Hoy festejo; for an ordered trip it was left out («no wardrobe yet»)."""
    from test_viaje_etapas import elegir
    uid, cl = persona(web_ctx, "c1l@x.com")
    assert elegir(cl, "", pais=CAMINO).status_code == 200
    with web_ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona=CAMINO, clave="botas", fecha=D0, avisado=True))
        db.add(Premio(usuario_id=uid, zona=CAMINO, clave="mascota", fecha=D0, eleccion="burro", avisado=True))
        db.commit()
    tarjeta = cl.get("/data.json").json()["ui"]["viaje"]
    assert tarjeta["viste"] == ["botas"] and tarjeta["mascota"] == "burro"


def test_the_backfill_notice_is_painted_once_on_the_trip_page(web_ctx):
    from test_viaje_orden_pantalla import abrir
    from test_camino_orden_viaje import sembrar_viejo
    from test_pantallas_node import Mundo
    from web import viajes_en_orden
    m = Mundo(web_ctx)
    uid, cl = m.persona("Relleno", con_datos=True)
    sembrar_viejo(web_ctx, uid, "lugo")
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    out = abrir(m, cl, "#viaje/mio", """
q("#v-pais button").find((b) => b.textContent === "Camino de Santiago").click(); await asentar(10);
return { avisos: q(".vo-aviso").map((p) => p.textContent) };
""")
    assert len(out["avisos"]) == 1 and "Lugo" in out["avisos"][0] and out["avisos"][0].startswith("Tu Camino ya cuenta")
