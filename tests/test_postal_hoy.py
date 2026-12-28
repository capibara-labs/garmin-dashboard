"""A week on Hoy (site/postal_hoy.js, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 8): the card of the new postcards on Hoy and on the list of Viajes,
outside the celebration queue (node, tests/dom_sitio.js, with the real data.json of the test app)."""
import json

from ayudas import csrf_de
from test_pantallas_node import HOY, exigir, pintar, pytestmark  # noqa: F401  (pytestmark: without node, skip)
from test_postal_pantalla import STAMP, TOWN, postcards, tap, world  # noqa: F401  (postcards: the content of these tests)
from test_sitio_arte import con_node
from test_sitio_celebra_hoy import _node

BOTH = ["#hoy", "#viaje"]
TODAY = HOY.date()
CARD = """
const q = (s) => document.querySelector(s), all = (s) => [...document.querySelectorAll(s)];
const card = () => q(".ph-card");
"""


def test_one_postcard_on_hoy_and_on_viajes(web_ctx):
    _, _, answers = world(web_ctx, since=TODAY)
    answers["/data.json"]["ui"]["postales"] = answers["/data.json"]["ui"]["postales"][:1]
    res = pintar(answers, BOTH, espera={r: {"card": ".ph-card"} for r in BOTH}, cuenta={r: {"cards": ".ph-card"} for r in BOTH}, guion=CARD + """
return { text: card().textContent, rows: all(".ph-abrir").length, title: !!q(".ph-titulo"), fresh: all(".ph-vista").length };
""")
    exigir(res, BOTH)
    assert [p["cuenta"]["cards"] for p in res["pantallas"]] == [1, 1]   # one node, never twice
    r = res["guion"]
    assert "Ganaste la postal de Progreso" in r["text"] and "Tu viaje" in r["text"]
    assert "Este aviso se quita el " in r["text"] and "La postal se queda guardada en tu Pasaporte." in r["text"]   # says it once, and that nothing is lost
    assert "Está aquí hasta" not in r["text"]
    assert r["rows"] == 1 and not r["title"] and r["fresh"] == 0


def test_several_are_one_card_and_opening_keeps_it(web_ctx):
    _, _, answers = world(web_ctx, since=TODAY)
    r = tap(answers, CARD + """
const title = q(".ph-titulo").textContent, rows = all(".ph-abrir").length;
const closed = [q(".ph-lista").hidden, q(".ph-resumen").getAttribute("aria-expanded")];
const notes = all(".ph-nota").length, text = card().textContent;
q(".ph-resumen").click();
const opened = [q(".ph-lista").hidden, q(".ph-resumen").getAttribute("aria-expanded")];
const button = q(".ph-abrir");
button.click(); await asentar(80);
const open = !!q(".postal-papel");
q(".postal-cerrar").click();
return { title, rows, closed, opened, notes, text, open, still: all(".ph-abrir").length, seen: all(".ph-vista").length, same: document.activeElement === button,
  stored: JSON.parse(localStorage.getItem(`vistos-${VISTOS.cuenta()}`)) };
""", ["#hoy"])
    assert r["title"].startswith("Ganaste 2 postales · ") and r["rows"] == 2 and r["open"]
    assert r["closed"] == [True, "false"] and r["opened"] == [False, "true"]   # one closed row by default; a tap opens the list
    assert r["notes"] == 1 and r["text"].count("Este aviso se quita el ") == 1 and "Está aquí hasta" not in r["text"]   # said once for the whole card
    assert r["rows"] == 2 and r["open"] and r["still"] == 2 and r["seen"] == 1 and r["same"]
    assert r["stored"][f"p:{STAMP}"][2] == "abierta" and f"p:{TOWN}" not in r["stored"]


def test_the_cross_dismisses_it_on_the_other_phone_too(web_ctx):
    _, cl, answers = world(web_ctx, since=TODAY)
    r = tap(answers, CARD + """
q(".ph-quitar").click();
const queue = JSON.parse(localStorage.getItem(`vistos-cola-${VISTOS.cuenta()}`));
return { gone: !card(), queue };
""", ["#hoy"])
    closed = [c for c in r["queue"] if c["k"].startswith("p:")]
    assert r["gone"] and [c["k"] for c in closed] == [f"p:{STAMP}", f"p:{TOWN}"] and all(c["cerrada"] for c in closed)
    assert cl.post("/api/vistos", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "cambios": json.dumps(closed)}).status_code == 200
    answers["/data.json"] = cl.get("/data.json").json()   # the other phone: the fresh data of the account
    assert not answers["/data.json"]["ui"].get("postales")
    res = pintar(answers, BOTH, cuenta={x: {"cards": ".ph-card"} for x in BOTH})
    exigir(res, BOTH)
    assert [p["cuenta"]["cards"] for p in res["pantallas"]] == [0, 0]


def test_the_goal_offers_what_is_next_and_without_postcards_hoy_is_as_before(web_ctx):
    _, _, answers = world(web_ctx, since=TODAY)
    answers["/data.json"]["ui"]["postales"][0]["sigue"] = "#viaje/mio"
    r = tap(answers, CARD + 'return [q(".ph-sigue").getAttribute("href"), q(".ph-sigue").textContent];', ["#hoy"])
    assert r == ["#viaje/mio", "Elegir qué sigue"]
    del answers["/data.json"]["ui"]["postales"]
    assert tap(answers, CARD + 'return [!!card(), all("#vista-hoy .ph-abrir").length];', ["#hoy"]) == [False, 0]


def test_a_record_of_the_same_day_shows_too(web_ctx):
    _, _, answers = world(web_ctx, since=TODAY)
    data = answers["/data.json"]
    day = data["generado"][:10]
    data["celebraciones"] = {"cuerpo": None, "hoy": [{"id": f"record:1000:{day}", "tipo": "record", "fecha": day, "nombre": "1 km",
                                                     "antes_s": 300, "ahora_s": 290}]}
    data["ui"]["vistos"] = {"subido": True, "marcas": {k: ["2026-11-01", "2026-11-01", None] for k in ("i:hoy", "i:cuerpo", "i:subido")}}
    r = tap(answers, CARD + """
const quick = globalThis.setTimeout;
globalThis.setTimeout = (f) => quick(f, 0);
CELEBRA_HOY.revisar();
await asentar(80);
CELEBRA_HOY.revisar();
const nodes = [...q("#vista-hoy").children];
return { celebration: nodes.findIndex((n) => n.classList.contains("cel-hueco")), postcard: nodes.indexOf(card()), cards: all(".ph-card").length };
""", ["#hoy"])
    assert r == {"celebration": 0, "postcard": 1, "cards": 1}


@con_node
def test_the_arrival_that_won_a_postcard_has_no_stamp_row():
    r = _node("""
const arrival = (extra) => ({ llegada: { id: "p-x-ida-1", ruta: "Progreso", veces: 1, sello: {}, href_pasaporte: "#p", premios: [], ...extra } });
const prize = { clave: "baile1", href: "#monito/yucatan", titulo: "Un baile nuevo" };
const card = (x) => { const c = CELEBRA_HOY.contenidoViajes([], {}, [x]); return c && [c.titulo, c.filas.map((f) => f.id)]; };
console.log(JSON.stringify([card(arrival({})), card(arrival({ postal: true })), card(arrival({ postal: true, premios: [prize] }))]));
""")
    plain, silent, with_prize = r
    assert plain[1] == ["sello:p-x-ida-1"] and silent is None
    assert with_prize[1] == ["premio_yucatan_baile1"] and with_prize[0] == plain[0]
