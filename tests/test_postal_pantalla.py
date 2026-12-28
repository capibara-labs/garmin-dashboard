"""The postcard screen (site/postal.js, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 7): opened from the passport with the real answers of the test app,
its leaves, going back to the same stamp, what it says without a postcard or without network, and the drawing's animation (node, tests/dom_sitio.js)."""
import re

import pytest

from postales_ayudas import content
from test_pantallas_node import HOY, Mundo, exigir, pintar, pytestmark  # noqa: F401  (pytestmark: without node, skip)
from test_sitio_arte import SITE
from web import viajes_en_orden
from web.modelos import PasoLugar, Sello

ZONE = "yucatan_orden"
STAGE = "yu_progreso"
STAMP = f"{ZONE}/{STAGE}/p"
TOWN = f"{STAMP}/dzibilchaltun"
PASSPORT = ["#viaje/mio/pasaporte"]


@pytest.fixture(autouse=True)
def postcards(tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["progreso"], towns=["dzibilchaltun"])


def world(web_ctx, since=None, **visit):
    """A person with the stamp of Progreso and the town passed on the way; (world, client, the captured answers)."""
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True, **visit)
    day = HOY.date()
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
        db.add(Sello(usuario_id=uid, pais=ZONE, ruta=STAGE, clave="p", fecha=day, idas=1, ultima=day, postal_desde=since))
        db.add(PasoLugar(usuario_id=uid, pais=ZONE, ruta=STAGE, clave="p", lugar="dzibilchaltun", fecha=day, postal_desde=since))
        db.commit()
    answers = m.capturar(cl)
    for url in (f"/api/postales/{STAMP}", f"/api/postales/{STAMP}?lugar=dzibilchaltun"):
        r = cl.get(url)
        assert r.status_code == 200, r.text
        answers[url] = r.json()
    return m, cl, answers


def tap(answers, guion, routes=PASSPORT):
    res = pintar(answers, routes, guion=guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    return res["guion"]


# what the script of each case uses: open a postcard by its button and read what is on it
HELPERS = """
const q = (s) => document.querySelector(s), all = (s) => [...document.querySelectorAll(s)];
const open = async (id) => { const b = q(`[data-id="${id}"]`); b.click(); await asentar(80); return b; };
const track = () => { const p = q(".postal-pista"); p.scrollTo = ({ left }) => { p.scrollLeft = left; p.toca("scroll"); }; return p; };
const label = () => q(".postal-sig").textContent;
"""


def test_the_passport_opens_it_and_closing_goes_back_to_the_same_stamp(web_ctx):
    _, _, answers = world(web_ctx)
    r = tap(answers, HELPERS + f"""
const stamp = await open("{STAMP}");
track();
const out = {{ leaves: all(".postal-hoja").length, dots: all(".postal-puntos i").length, message: q(".postal-mano").textContent,
  stamp: !!q(".postal-timbre"), more: !!q(".postal-mas"), trip: q(".postal-viaje").textContent, labels: [label()], inert: !!q("#app").inert,
  scene: !!q(".postal-dibujo").children.length, centered: all(".postal-hoja-centrada").length }};
for (let i = 0; i < 4; i++) {{ q(".postal-sig").click(); out.labels.push(label()); }}
q(".postal-sig").click(); out.labels.push(label());
q(".postal-cerrar").click();
out.closed = !q(".postal-capa"); out.focus = document.activeElement === stamp; out.free = !q("#app").inert;
return out;
""")
    assert r["leaves"] == r["dots"] == 5 and r["stamp"] and r["more"] and r["trip"] == "Ver el viaje" and r["inert"] and r["scene"]
    assert r["centered"] == 0   # with «Más de este sello» the picture stays on top: opening the panel never moves it
    assert "¡Ya llegué a Progreso!" in r["message"] and r["message"].endswith("Ana")
    assert r["labels"] == ["Ver fotos reales ›", "Siguiente ›", "Siguiente ›", "Leer su historia ›", "Volver al dibujo", "Ver fotos reales ›"]
    assert r["closed"] and r["focus"] and r["free"]


def test_a_town_has_two_leaves_without_stamp_or_story(web_ctx):
    _, _, answers = world(web_ctx)
    r = tap(answers, HELPERS + f"""
const out = {{ row: q(".p-pueblos").textContent }};
await open("{TOWN}");
track();
out.leaves = all(".postal-hoja").length; out.stamp = !!q(".postal-timbre"); out.story = !!q(".postal-cuento"); out.more = !!q(".postal-mas");
out.message = q(".postal-mano").textContent; out.labels = [label()];
out.centered = all(".postal-hoja-centrada").length;
q(".postal-sig").click(); out.labels.push(label());
return out;
""")
    assert r["centered"] == 1   # the drawing leaf of a town sits in the middle; the photo leaf keeps its own layout
    assert "Postales de los pueblos · 1 de " in r["row"]
    assert r["leaves"] == 2 and not r["stamp"] and not r["story"] and not r["more"] and r["message"].startswith("¡Pasé por Dzibilchaltún!")
    assert r["labels"] == ["Ver la foto real ›", "Volver al dibujo"]


def test_without_a_postcard_or_network_it_says_so(web_ctx):
    _, _, answers = world(web_ctx)
    del answers[f"/api/postales/{STAMP}"]
    r = tap(answers, HELPERS + f"""
await open("{STAMP}");
const out = [q(".postal-aviso").textContent];
q(".postal-cerrar").click();
const good = globalThis.fetch;
globalThis.fetch = async () => {{ throw new Error("offline"); }};
await open("{STAMP}");
out.push(q(".postal-aviso").textContent, q(".postal-cuerpo button").textContent);
globalThis.fetch = good;
return out;
""")
    assert r == ["Esta postal no está disponible.", "No pudimos traer tu postal. Revisa tu conexión.", "Reintentar"]


def test_every_text_is_painted_as_text_and_only_https_is_linked(web_ctx):
    _, _, answers = world(web_ctx)
    card = answers[f"/api/postales/{STAMP}"]
    card["mensaje"] = card["lugar"] = card["historia"][0] = '<img src=x onerror="boom()">'
    card["fotos"][0]["autor"] = "<b>x</b>"
    card["fotos"][0]["liga"] = "javascript:boom()"
    r = tap(answers, HELPERS + f"""
await open("{STAMP}");
return {{ injected: all(".postal-capa img").length, message: q(".postal-mano").textContent, links: all(".postal-capa a[href]").map((a) =>
  [a.getAttribute("href"), a.getAttribute("rel")]) }};
""")
    assert r["injected"] == 3 and r["message"].startswith("<img")   # only the three photos
    assert not [href for href, _ in r["links"] if href.startswith("javascript")]
    assert [rel for href, rel in r["links"] if href.startswith("https:")] == ["noopener", "noopener"]


def test_the_drawing_moves_only_while_its_leaf_is_on_screen(web_ctx):
    _, _, answers = world(web_ctx)
    motion = """
const queue = []; let now = 0, cancelled = 0;
globalThis.requestAnimationFrame = (f) => queue.push(f);
globalThis.cancelAnimationFrame = () => { cancelled++; queue.length = 0; };
const frames = (n) => { let ran = 0; for (let i = 0; i < n && queue.length; i++) { now += 64; queue.shift()(now); ran++; } return ran; };
"""
    r = tap(answers, HELPERS + motion + f"""
globalThis.matchMedia = () => ({{ matches: false }});
await open("{STAMP}");
const p = track(), out = {{ first: frames(10) }};
q(".postal-sig").click(); out.away = frames(10);
q(".postal-ant").click(); out.back = frames(500); out.done = queue.length;
q(".postal-dibujo").click(); out.again = frames(3);
q(".postal-cerrar").click(); out.closed = frames(10);
globalThis.matchMedia = () => ({{ matches: true }});
await open("{STAMP}"); out.still = queue.length;
return out;
""")
    assert r["first"] == 10 and r["away"] == 0 and r["done"] == 0 and r["again"] == 3 and r["closed"] == 0 and r["still"] == 0
    assert 80 < r["back"] < 110   # 6.4 s in all, then it stays


def test_the_link_of_a_notice_opens_it_over_the_passport(web_ctx):
    _, _, answers = world(web_ctx)
    res = pintar(answers, [f"#postal/{STAMP}"], guion=HELPERS + "await asentar(80); return [!!q('.postal-papel'), location.hash];")
    exigir(res, [f"#postal/{STAMP}"])
    assert res["guion"] == [True, "#viaje/mio/pasaporte"]


def test_the_font_and_the_files_are_served_and_only_loaded_on_opening(web_ctx):
    cl = web_ctx.cliente()
    for url in ("/postal.js", "/postal.css", "/postal_hoy.js", "/fuentes/Caveat-latin.woff2"):
        assert cl.get(url).status_code == 200, url
    index = (SITE / "index.html").read_text(encoding="utf-8")
    assert '<script src="postal.js"' not in index and 'rel="stylesheet" href="postal.css"' not in index and "Caveat" not in index
    assert "Caveat" not in (SITE / "styles.css").read_text(encoding="utf-8") + (SITE / "tokens.css").read_text(encoding="utf-8")


SUMMARY = f"/api/viaje/resumen?pais={ZONE}&etapa={STAGE}"
# a history that really goes back, as the browser's: the node one only remembers the hash
HISTORY = """
const entries = [null]; const log = [];
history.pushState = (s) => { entries.push(s); history.state = s; log.push(Object.keys(s)[0]); };
history.back = () => { entries.pop(); history.state = entries[entries.length - 1]; log.push("back"); window.dispatchEvent({ type: "popstate" }); };
const key = (k) => (document.escuchas.keydown || []).slice().forEach((f) => f({ type: "keydown", key: k, preventDefault() {} }));
const layers = () => [!!q(".resumen-capa"), !!q(".postal-capa")];
let asked = 0; const real = globalThis.fetch;
globalThis.fetch = (u, o) => { if (String(u).includes("/viaje/resumen")) asked += 1; return real(u, o); };
"""


def with_summary(web_ctx):
    """The world of `world` with the answer of the summary of that stage (the finished one of the server, made by hand)."""
    m, cl, answers = world(web_ctx)
    place = {"nombre": "Mérida", "dibujo": "casa", "lon": -89.6, "lat": 20.97, "km": 0, "sello": True}
    answers[SUMMARY] = {"estado": "llegada", "pais": ZONE, "viaje": "Yucatán", "origen": {"nombre": "Mérida"}, "meta": {"nombre": "Progreso"},
                        "grupo": False, "caminar": False, "total": 36, "km": 36, "antes": None, "contar": False,
                        "paradas": [place, {**place, "nombre": "Progreso", "lat": 21.28, "km": 36}],
                        "costa": [[-90, 21.4], [-89, 21.4], [-89, 20.5], [-90, 20.5]], "sigue": None, "faltan_meta": 0,
                        "reparto": [{"color": 1, "km": 36, "nombre": "Ana"}], "corredores": [{"yo": True, "color": 1, "viste": []}],
                        "resto": 0, "escena_salida": "salida", "escena_llegada": "llegada-progreso", "postal": STAMP}
    return m, cl, answers


@pytest.mark.parametrize("how", ["history.back()", 'key("Escape")', 'q(".resumen-cerrar").click()'])
def test_the_trip_opens_over_the_postcard_and_leaving_closes_only_the_top_layer(web_ctx, how):
    _, _, answers = with_summary(web_ctx)
    r = tap(answers, HELPERS + HISTORY + f"""
await open("{STAMP}");
const pista = track(); q(".postal-sig").click();
const trip = q(".postal-viaje");
trip.click(); trip.click(); await asentar(80);
const out = {{ open: layers(), one: all(".resumen-capa").length, asked, under: !!q(".postal-capa").inert }};
{how}; await asentar(5);
out.top = layers(); out.same = [q(".postal-pista") === pista, pista.scrollLeft === pista.clientWidth, document.activeElement === trip];
out.free = !q(".postal-capa").inert;
key("Escape"); await asentar(5);
out.both = layers(); out.log = log;
return out;
""")
    assert r["open"] == [True, True] and r["one"] == 1 and r["asked"] == 1 and r["under"]
    assert r["top"] == [False, True] and r["same"] == [True, True, True] and r["free"]
    assert r["both"] == [False, False] and r["log"] == ["postal", "resumen", "back", "back"]


def test_a_change_of_screen_closes_both_and_the_last_picture_opens_no_second_postcard(web_ctx):
    _, _, answers = with_summary(web_ctx)
    r = tap(answers, HELPERS + HISTORY + f"""
await open("{STAMP}");
track();
q(".postal-viaje").click(); await asentar(80);
q(".resumen-abrir").click(); await asentar(40);
const out = {{ back: layers(), postcards: all(".postal-capa").length, log: log.slice() }};
q(".postal-viaje").click(); await asentar(80);
history.state = null; window.dispatchEvent({{ type: "popstate" }}); window.dispatchEvent({{ type: "hashchange" }});
await asentar(20);
out.gone = layers(); out.free = !q("#app").inert;
return out;
""")
    assert r["back"] == [False, True] and r["postcards"] == 1 and r["log"] == ["postal", "resumen", "back"]
    assert r["gone"] == [False, False] and r["free"]


def test_a_centered_leaf_keeps_to_the_top_when_it_is_taller_than_the_card():
    css = (SITE / "postal.css").read_text(encoding="utf-8")
    assert re.search(r"\.postal-hoja-centrada > \.postal-marco \{ margin-top: auto; \}", css)
    assert re.search(r"\.postal-hoja-centrada > \.postal-txt \{ flex: 0 1 auto; margin-bottom: auto; \}", css)
    assert "justify-content: center" not in css[css.index(".postal-hoja-centrada"):css.index(".postal-marco {")]
