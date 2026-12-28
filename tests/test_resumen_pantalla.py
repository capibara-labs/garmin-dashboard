"""The screen of the animated summary (site/resumen_viaje.js, docs/PLAN_POSTALES_Y_RESUMEN.md, phases 11 and 12) with the real answers of the test app:
it loads its files only on opening, plays, pauses, skips and replays, closes without leaving frames, shows only the last picture with reduced
motion and writes the server's words as text (node, tests/dom_sitio.js)."""
import pytest

from test_pantallas_node import HOY, Mundo, pintar, pytestmark  # noqa: F401  (pytestmark: without node, skip)
from test_sitio_arte import SITE
from web import viaje_etapas, viajes_en_orden
from web.modelos import Usuario

ZONE = "yucatan_orden"
URL = f"/api/viaje/resumen?pais={ZONE}"


@pytest.fixture
def answers(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
        viaje_etapas.elegir(db, db.get(Usuario, uid), ZONE, None, HOY.date(), "correr")
    out = m.capturar(cl)
    r = cl.get(URL)
    assert r.status_code == 200, r.text
    out[URL] = r.json()
    return out


def middle(answers, km=30, group=False):
    """The answer turned into one half way through."""
    d = answers[URL]
    d.update(estado="camino", km=km, sigue={"nombre": "Progreso", "faltan": 10}, faltan_meta=round(d["total"] - km, 1))
    d["reparto"] = [{"color": 1, "km": km, "nombre": "Ana"}]
    if group:
        d["grupo"] = True
        d["reparto"] = [{"color": i + 1, "km": 4, "nombre": f"P{i}"} for i in range(7)] + [{"color": 0, "km": 2, "nombre": None}]
        d["corredores"] = [{"yo": not i, "color": i + 1, "viste": []} for i in range(3)]
        d["resto"] = 5
    return answers


HELPERS = f"""
const q = (s) => document.querySelector(s), all = (s) => [...document.querySelectorAll(s)];
const queue = []; let now = 0;
performance.now = () => now;
globalThis.requestAnimationFrame = (f) => queue.push(f);
globalThis.cancelAnimationFrame = () => {{ queue.length = 0; }};
const run = (seconds) => {{ let n = 0; for (; n < seconds * 20 && queue.length; n++) {{ now += 50; queue.shift()(now); }} return n / 20; }};
const open = async (motion = true) => {{
  globalThis.matchMedia = () => ({{ matches: !motion }});
  const ok = await abrirResumen("{URL}");
  await asentar(20);
  return ok;
}};
const text = () => [q(".resumen-arriba h2").textContent, q(".resumen-detalle").textContent, q(".resumen-num").textContent,
  q(".resumen-sub").textContent];
const bar = () => Number(q(".resumen-mandos input").value);
"""


def tap(answers, script, route="#viaje"):
    res = pintar(answers, [route], guion=HELPERS + script)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    return res["guion"]


def test_it_plays_pauses_skips_replays_and_closes_clean(answers):
    r = tap(middle(answers), """
const out = { before: typeof RESUMEN };
out.ok = await open();
out.start = text(); out.inert = !!q("#app").inert; out.teams = all(".resumen-vista .v-peloton").length;
out.ran = run(1); out.moved = bar() > 0;
q(".resumen-pausa").click(); out.paused = [queue.length, q(".resumen-pausa").textContent];
q(".resumen-pausa").click(); out.again = queue.length;
q(".resumen-toca").click(); out.skipped = bar();
document.hidden = true; document.toca("visibilitychange"); out.hidden = queue.length;
document.hidden = false; document.toca("visibilitychange"); out.back = queue.length;
out.rest = run(60); out.end = [bar(), queue.length, q(".resumen-pausa").textContent]; out.last = text();
out.people = all(".resumen-gente span").length;
q(".resumen-repetir").click(); out.replay = [bar(), queue.length];
q(".resumen-cerrar").click();
out.closed = [!q(".resumen-capa"), queue.length, !!q("#app").inert];
return out;
""")
    assert r["before"] == "undefined" and r["ok"] and r["inert"] and r["teams"] == 1
    assert r["start"][0].startswith("De Mérida a ") and r["start"][3].startswith("y ")
    assert r["ran"] == 1 and r["moved"] and r["paused"] == [0, "Seguir"] and r["again"] == 1
    assert r["skipped"] == round(2.8 / 11.4 * 1000) and r["hidden"] == 0 and r["back"] == 1
    assert r["end"] == [1000, 0, "Ver"] and r["people"] == 1
    assert r["last"][2].startswith("Llevo 30 de ") and r["last"][3].startswith("Faltan ")
    assert r["replay"] == [0, 1] and r["closed"] == [True, 0, False]


def test_reduced_motion_shows_only_the_last_picture_with_everything(answers):
    r = tap(middle(answers, group=True), """
await open(false);
return { frames: queue.length, at: bar(), quiet: q(".resumen-mandos").classList.contains("resumen-quieto"), words: text(),
  chips: all(".resumen-gente span").map((n) => n.textContent), more: q(".resumen-gente b").textContent,
  road: all(".resumen-ya span").length };
""")
    assert r["frames"] == 0 and r["at"] == 1000 and r["quiet"]
    assert r["words"][2].startswith("Llevamos 30 de ")
    assert r["chips"] == ["P0 4 km", "P1 4 km", "P2 4 km", "P3 4 km", "P4 4 km", "los demás 2 km"] and r["more"] == "y 2 más"
    assert r["road"] == 8


def test_the_words_of_the_server_go_in_as_text(answers):
    d = middle(answers)[URL]
    bad = '<img src=x onerror="boom()">'
    d["origen"]["nombre"] = d["meta"]["nombre"] = d["viaje"] = d["reparto"][0]["nombre"] = bad
    for stop in d["paradas"]:
        stop["nombre"] = bad
    r = tap(answers, """
await open(false);
return { injected: all(".resumen-capa img").length, title: text()[0], label: q(".resumen-rotulo").textContent };
""")
    assert r["injected"] == 0 and "<img" in r["title"] and r["label"] == bad


def test_the_files_are_served_and_only_loaded_on_opening(web_ctx):
    cl = web_ctx.cliente()
    index = (SITE / "index.html").read_text(encoding="utf-8")
    for name in ("resumen_guion.js", "resumen_viaje.js", "resumen.css"):
        assert cl.get(f"/{name}").status_code == 200, name
        assert f'href="{name}"' in index and f'<script src="{name}"' not in index and f'rel="stylesheet" href="{name}"' not in index


def arrived(answers, postcard=True):
    """The answer turned into the arrival at the goal."""
    d = answers[URL]
    d.update(estado="llegada", km=d["total"], sigue=None, faltan_meta=0, escena_llegada="llegada-progreso",
             postal="yucatan_orden/yu_progreso/p" if postcard else None)
    d["reparto"] = [{"color": 1, "km": d["total"], "nombre": "Ana"}]
    return answers


ARRIVAL = """
const seek = (t) => { const r = q(".resumen-mandos input"); r.value = String(Math.round(t / 16 * 1000)); r.toca("input"); };
const bits = () => all(".resumen-confeti rect").filter((n) => Number(n.getAttribute("opacity")) > 0).length;
const shown = (s) => q(s).getAttribute("visibility") !== "hidden";
const strands = () => all(".resumen-liston").map((n) => n.getAttribute("d"));
"""


def test_the_cities_the_ribbon_and_the_confetti(answers):
    r = tap(arrived(answers), ARRIVAL + """
await open();
const out = { scenes: ["salida-merida", "llegada-progreso"].map((id) => ESCENAS.propias().includes(id)) };
out.start = [shown(".resumen-salida"), shown(".resumen-llegada"), shown(".resumen-delante")];
seek(5); out.route = [shown(".resumen-salida"), shown(".resumen-llegada"), shown(".resumen-delante")];
seek(8.6); out.before = [shown(".resumen-llegada"), shown(".resumen-delante"), bits()]; const whole = strands();
seek(9.6); out.after = [bits(), strands().every((d, i) => d !== whole[i])];
seek(15.9); out.stopped = bits();
const map = q(".resumen-vista svg").children;
const where = (test) => map.findIndex(test);
const team = where((n) => n.classList.contains("v-peloton"));
out.layers = [where((n) => n.querySelector(".resumen-lejos") !== null) < team, team < where((n) => n.classList.contains("resumen-delante"))];
out.teams = all(".resumen-vista .v-peloton").length; out.poles = [all(".resumen-lejos").length, all(".resumen-cerca").length];
out.pieces = all(".resumen-confeti rect").length; out.ribbonText = all(".resumen-palo text").length;
return out;
""")
    assert r["scenes"] == [True, True]
    assert r["start"] == [True, False, False] and r["route"] == [False, False, False]
    assert r["before"] == [True, True, 0] and r["after"][0] > 20 and r["after"][1] and r["stopped"] == 0
    assert r["layers"] == [True, True] and r["teams"] == 1 and r["poles"] == [1, 1] and r["pieces"] == 64 and r["ribbonText"] == 0


def test_the_picture_becomes_the_postcard_and_opens_it_after_leaving(answers):
    r = tap(arrived(answers), ARRIVAL + """
await open();
const log = []; let state = null;
history.pushState = (s) => { state = s; log.push(Object.keys(s)[0]); };
history.back = () => { log.push("back"); };
Object.defineProperty(history, "state", { configurable: true, get: () => state });
q(".resumen-cerrar").click(); window.dispatchEvent({ type: "popstate" });
await open(); log.length = 0;
const out = {};
seek(12); out.early = q(".resumen-abrir").hidden;
seek(15); out.late = [q(".resumen-abrir").hidden, q(".resumen-abrir").getAttribute("aria-label"), q(".resumen-papel").style.opacity,
  q(".resumen-foto").style.clipPath.startsWith("inset("), Number(q(".resumen-timbre").style.opacity), q(".resumen-papel p").textContent];
out.words = text(); out.bar = bar();
q(".resumen-abrir").click(); q(".resumen-abrir").click(); out.waiting = [log.slice(), !!q(".resumen-capa"), queue.length];
window.dispatchEvent({ type: "popstate" }); await asentar(20);
out.after = [log.slice(), !q(".resumen-capa"), !!q(".postal-capa"), typeof POSTAL !== "undefined" && POSTAL.abierta()];
return out;
""")
    assert r["early"] and r["late"][0] is False and r["late"][1] == "Ver la postal" and r["late"][2] == "1" and r["late"][3]
    assert r["late"][4] == 1 and r["late"][5].startswith("Corrí ")
    assert r["words"][0].startswith("Mi postal de ") and r["words"][3] == "Toca la postal para abrirla"
    assert r["bar"] == round(15 / 16 * 1000)
    assert r["waiting"] == [["back"], True, 0]
    assert r["after"] == [["back", "postal"], True, True, True]


def test_without_a_postcard_it_ends_in_the_party_with_the_stamp(answers):
    r = tap(arrived(answers, postcard=False), ARRIVAL + """
await open(); run(60);
return { open: !!q(".resumen-abrir"), paper: !!q(".resumen-papel"), stamp: Number(q(".resumen-timbre").style.opacity),
  city: shown(".resumen-llegada"), title: text()[0], frames: queue.length };
""")
    assert not r["open"] and not r["paper"] and r["stamp"] == 1 and r["city"] and r["title"].startswith("¡Llegué a ") and r["frames"] == 0


def test_closing_half_way_leaves_nothing_running(answers):
    r = tap(arrived(answers), """
await open(); run(9); const running = queue.length;
q(".resumen-cerrar").click();
return { running, frames: queue.length, layer: !!q(".resumen-capa"), postcard: !!q(".postal-capa") };
""")
    assert r == {"running": 1, "frames": 0, "layer": False, "postcard": False}


@pytest.mark.parametrize("step, plain", [(16, False), (60, True)])
def test_a_slow_phone_gets_a_plain_fade_on_the_next_city(answers, step, plain):
    r = tap(arrived(answers), ARRIVAL + f"""
await open();
const next = () => {{ now += {step}; queue.shift()(now); }};
const box = () => q(".resumen-vista svg").getAttribute("viewBox").split(" ").map(Number)[2];
const clock = () => Number(q(".resumen-mandos input").value) / 1000 * 16;
while (clock() < 7.9) next();
return {{ width: box(), masked: !!q(".resumen-llegada > g").getAttribute("mask") }};
""")
    assert (r["width"] == 400) is plain and r["masked"] is not plain, r
