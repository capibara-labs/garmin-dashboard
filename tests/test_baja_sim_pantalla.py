"""Fixes found by the simulation baja1, the screens (node): BJ-3 tabs and passport, BJ-4 taps, BJ-5 the sheet, BJ-6/7 the texts of the page,
BJ-8 the list of trips, BJ-9 the texts, BJ-11 the drawing details, BJ-12 the goal. The data is in `test_baja_sim_arreglos.py`."""
from test_viaje_orden_pantalla import abrir, persona_en_baja
from test_pantallas_node import Mundo, pintar
from test_viaje_orden_pantalla import GRABA_POST
from web import viajes_en_orden


def test_bj5_the_sheet_closes_with_the_button_and_escape_and_gives_the_focus_back(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
const hoja = () => q("dialog.vo-hoja")[0];
const nodo = () => q('.vo-nodo[data-etapa="bc_ensenada"]')[0];
nodo().click(); await asentar(5);
const abierta = [hoja().open, hoja().querySelector("h3").textContent, q(".vo-hueco").length];
hoja().querySelector(".vo-quitar").click(); await asentar(5);
const trasBoton = [hoja().open, document.activeElement && document.activeElement.getAttribute("data-etapa")];
q('.vo-fila[data-etapa="bc_ensenada"]')[0].click(); await asentar(5);
hoja().close(); await asentar(5);
const trasEsc = [hoja().open, document.activeElement && document.activeElement.getAttribute("data-etapa"),
  document.activeElement && document.activeElement.className];
return { abierta, trasBoton, trasEsc };
""")
    assert out["abierta"] == [True, "Tijuana a Ensenada", 0]
    assert out["trasBoton"] == [False, "bc_ensenada"] and out["trasEsc"][:2] == [False, "bc_ensenada"] and "vo-fila" in out["trasEsc"][2]


def test_bj4_the_stage_buttons_are_the_last_thing_in_the_map_and_big_enough(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
const big = MAPA_GRANDE.ultimo;   // the piece map lives in Tu viaje and in the group screen: one is put on this page to look at it
const made = MAPA_GRANDE.pieza(big.trip, big.trip.pieza_actual, { ...big.ops, estado: {} });
document.querySelector(".vo-card").append(made.box);
if (!made.built) made.build();   // the shim's IntersectionObserver never fires
const mapas = [...q(".vo-mapa"), ...q(".mg-fijo")];   // the fixed layers of the big map and of the piece map
const finales = mapas.map((svg) => { const h = svg.hijos; const ult = h.slice(-1)[0]; return [ult.getAttribute("class"), h.filter((x) => x.getAttribute("class") === "vo-nodo").length]; });
const aros = q(".vo-foco").length;
const area = q(".vo-nodo")[0].querySelector("circle").getAttribute("r");
return { finales, aros, area };
""")
    assert all(f[0] == "vo-nodo" for f in out["finales"]) and [f[1] for f in out["finales"]] == [9, 3]
    assert float(out["area"]) * 2 >= 44 and out["aros"] > 0


def test_bj3_the_trip_page_has_the_map_and_passport_tabs_and_shows_the_stamps(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
const tabs = q("#v-nivel button").map((b) => b.textContent);
q("#v-nivel-pas")[0].click(); await asentar(10);
const pas = [q(".vo-mapa").length + q(".mg-caja").length, q(".p-slot").length, texto(".p-sellos") !== null];
q("#v-nivel-mapa")[0].click(); await asentar(10);
return { tabs, pas, vuelve: q(".vo-mapa").length + q(".mg-caja").length };
""")
    assert out["tabs"] == ["Mapa", "Pasaporte"] and out["pas"][0] == 0 and out["pas"][1] >= 1 and out["vuelve"] == 1


def test_bj7_a_trip_left_aside_says_where_it_was_and_keeps_the_resume_button(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    capturado = m.capturar(cl)
    trip = capturado["/api/viaje"]["orden"]["viajes"][0]
    trip["activo"] = False
    trip["ruta_actual"] = None
    trip["retoma"] = {"id": "bc_san_quintin", "nombre": "San Quintín", "km_hechos": 3.7, "km": 64.0, "n": 2}
    res = pintar(capturado, ["#viaje/mio"], guion="""
[...document.querySelectorAll("#v-pais button")].find((b) => b.textContent === "Baja California").click(); await asentar(10);
return { meta: document.querySelectorAll(".vo-meta")[0].textContent, largo: document.querySelectorAll(".vo-et .vo-detalle")[0].textContent,
  boton: document.querySelectorAll("#vo-empezar")[0].textContent };
""")
    assert res["errores"] == [] and res["guion"] == {"meta": "Ibas en San Quintín: 3.7 de 64 km", "largo": "San Quintín, solo: 64 km",
                                                      "boton": "Seguir este viaje"}


def test_bj6_repeating_says_what_is_repeated_and_keeps_the_goal_line(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0, repite=True)
    out = abrir(m, cl, "#viaje/mio", """
return { meta: texto(".vo-meta"), sub: texto(".vo-sub") };
""")
    assert out["meta"].startswith("Repites Tijuana a Ensenada: 0 de 36 km")
    assert out["sub"].startswith("Cataviña te espera: llevas ") and out["sub"].endswith(" de 160 km")


def test_bj9_group_texts_are_plural_and_say_what_the_length_is_of(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    res = pintar(m.capturar(cl), [f"#juntos/{m.gid}/viaje"], guion="""
[...document.querySelectorAll("#v-pais button")].find((b) => b.textContent === "Baja California").click(); await asentar(10);
return { sub: document.querySelectorAll(".vo-sub")[0].textContent, largo: document.querySelectorAll(".vo-et .vo-detalle")[0].textContent,
  boton: document.querySelectorAll("#vo-empezar")[0].textContent, resumen: document.querySelectorAll(".vo-meta")[0].textContent };
""")
    assert res["errores"] == []
    assert res["guion"]["sub"] == "Todavía no empiezan este viaje." and res["guion"]["boton"] == "Empezar el viaje del grupo"
    assert res["guion"]["largo"] == "Primera etapa, entre todos: 109 km" and res["guion"]["resumen"].startswith("9 etapas, 1,638 km")


def test_bj9_the_total_follows_walking(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    res = pintar(m.capturar(cl), ["#viaje/mio"], guion=GRABA_POST + """
q("#v-pais button").find((b) => b.textContent === "Baja California").click(); await asentar(10);
const corriendo = texto(".vo-meta");
q("#vo-version button").find((b) => b.dataset.id === "caminar").click(); await asentar(5);
return { corriendo, caminando: texto(".vo-meta") };
""")
    assert res["errores"] == [] and res["guion"] == {"corriendo": "9 etapas, 546 km en total", "caminando": "9 etapas, 273 km en total"}


def test_bj12_at_the_end_of_the_whole_trip_it_says_so_and_offers_the_other_trips(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    capturado = m.capturar(cl)
    trip = capturado["/api/viaje"]["orden"]["viajes"][0]
    trip["completo"] = True
    trip["llego_meta"] = True
    trip["ultima_llegada"] = {"id": "bc_los_cabos", "nombre": "Los Cabos", "meta": True}
    res = pintar(capturado, ["#viaje/mio"], guion="""
const tarjeta = document.querySelectorAll(".vo-llego")[0];
const texto = tarjeta.textContent;
const botones = [...tarjeta.querySelectorAll("button")].map((b) => b.textContent);
tarjeta.querySelector("#vo-otro").click(); await asentar(5);
const hoja = document.querySelectorAll("dialog.vo-hoja")[0];
return { texto, botones, abierta: hoja.open, viajes: [...hoja.querySelectorAll(".vo-viaje")].map((b) => b.querySelector("b").textContent) };
""")
    assert res["errores"] == []
    assert res["guion"]["texto"].startswith("¡Terminaste Baja California!") and "otra vuelta" in res["guion"]["texto"]
    assert res["guion"]["botones"][0] == "Otro viaje" and res["guion"]["abierta"] is True
    assert "Baja California" in res["guion"]["viajes"] and len(res["guion"]["viajes"]) == 4   # the four trips in order; the old zones are not offered


def test_the_trip_page_has_one_map_that_opens_where_the_runner_is_with_the_whole_trip_in_it(web_ctx):
    """Pedro, 2026-12-26: the map of the piece and the map of the whole trip said the same twice."""
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
const map = MAPA_GRANDE.ultimo;
const shown = [q(".mg-caja").length, q(".vo-mapa").length, map.mode, q("#mg-cerca")[0].textContent];
q("#mg-cerca")[0].click();
const whole = [q(".mg-caja").length, map.mode, q("#mg-cerca")[0].textContent];
const order = q(".vo-card")[0].hijos.map((n) => n.getAttribute("class"));
return { shown, whole, order };
""")
    assert out["shown"] == [1, 0, "near", "Ver todo"] and out["whole"] == [1, "far", "Acercar"]
    order = out["order"]
    assert order.index("vo-leyenda") == next(i for i, c in enumerate(order) if "mg-caja" in c) + 1   # the map, what its marks mean, then the stages


def test_tapping_a_city_on_the_whole_view_brings_the_map_close_to_it_and_then_its_sheet_opens(web_ctx):
    """Pedro, 2026-12-26: two levels only; «Ver todo» is also the way to jump to a far city."""
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
const map = MAPA_GRANDE.ultimo;
const sheet = () => q("dialog.vo-hoja").filter((d) => d.open).length;
const city = () => q('.mg-caja .vo-nodo[data-etapa="bc_loreto"]')[0];
const home = [map.camera.state.cx, map.camera.state.cy];
q("#mg-cerca")[0].click();
const label = city().getAttribute("aria-label");
city().toca("click"); await asentar(4);
const node = map.built.near.built.nodes.find((n) => n.id === "bc_loreto");
const at = [map.camera.state.cx - node.x, map.camera.state.cy - node.y].map(Math.abs);
const jumped = [map.mode, q("#mg-cerca")[0].textContent, sheet(), at[0] < 1 && at[1] < 1];
city().toca("click"); await asentar(4);
const opened = [sheet(), map.mode];
q("dialog.vo-hoja")[0].close(); await asentar(4);
q("#mg-center")[0].click(); await asentar(60);
const back = Math.hypot(map.camera.state.cx - home[0], map.camera.state.cy - home[1]) < 1;
return { label, jumped, opened, back };
""")
    assert out["label"].startswith("Loreto") and out["label"].endswith("Acercar"), out
    assert out["jumped"] == ["near", "Ver todo", 0, True] and out["opened"] == [1, "near"] and out["back"], out


def test_a_trip_not_started_can_be_looked_at_close_by_tapping_a_city(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
q("#v-pais button").find((b) => b.textContent === "Camino de Santiago").click(); await asentar(10);
const map = MAPA_GRANDE.ultimo;
const before = [map.trip.pais, map.mode];
q(".mg-caja .vo-nodo").slice(-1)[0].toca("click"); await asentar(4);
return { before, after: map.mode, sheet: q("dialog.vo-hoja").filter((d) => d.open).length };
""")
    assert out == {"before": ["camino_santiago", "far"], "after": "near", "sheet": 0}, out
