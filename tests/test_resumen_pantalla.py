"""The screen of the animated summary (site/resumen_viaje.js, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 11) with the real answers of the test app:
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
