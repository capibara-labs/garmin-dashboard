"""The postcard screen (site/postal.js, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 7): opened from the passport with the real answers of the test app,
its leaves, going back to the same stamp, what it says without a postcard or without network, and the drawing's animation (node, tests/dom_sitio.js)."""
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
  stamp: !!q(".postal-timbre"), more: !!q(".postal-mas"), trip: q(".postal-viaje").hidden, labels: [label()], inert: !!q("#app").inert,
  scene: !!q(".postal-dibujo").children.length }};
for (let i = 0; i < 4; i++) {{ q(".postal-sig").click(); out.labels.push(label()); }}
q(".postal-sig").click(); out.labels.push(label());
q(".postal-cerrar").click();
out.closed = !q(".postal-capa"); out.focus = document.activeElement === stamp; out.free = !q("#app").inert;
return out;
""")
    assert r["leaves"] == r["dots"] == 5 and r["stamp"] and r["more"] and r["trip"] and r["inert"] and r["scene"]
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
q(".postal-sig").click(); out.labels.push(label());
return out;
""")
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
