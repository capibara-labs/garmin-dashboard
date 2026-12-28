"""B3 (docs/PLAN_VIAJES_EN_ORDEN.md): the screens of an ordered trip (Baja California) in node: the page of a person and of a group (map, list,
one action per stage, the goal arrival, the start), the Hoy card of the piece (drawings that never overlap, two names, the run since last seen).
With the switch off nothing of this exists (`test_pantallas_node.py` runs the old screens as before)."""
import json
import re
import subprocess

import pytest

from ayudas import csrf_de
from viaje import orden
from web import viajes_en_orden
from test_pantallas_node import SITE, Mundo, pintar
from test_sitio_viaje import HOY_DOM, con_node

ZONA = "baja_california"
ORDEN = orden.stage_ids(ZONA)
GRABA_POST = """
const registro = [];
const original = globalThis.fetch;
globalThis.fetch = (u, o) => {
  if (o && o.method === "POST") { registro.push([String(u), String(o.body)]); return original("/api/viaje"); }
  return original(u, o);
};
const q = (s) => [...document.querySelectorAll(s)];
const raiz = document;
const texto = (s) => (q(s)[0] || { textContent: null }).textContent;
"""


def persona_en_baja(web_ctx, km=0.0, repite=False):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Baja", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    csrf = csrf_de(cl.get("/grupos/nuevo").text)
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": ZONA, "ruta": ""}).status_code == 200
    if km:
        m.corre(uid, 25, km, "b1")
        cl.get("/api/viaje")
    if repite:
        assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": ZONA, "ruta": "bc_ensenada"}).status_code == 200
    return m, cl


def abrir(m, cl, ruta, guion):
    res = pintar(m.capturar(cl), [ruta], guion=GRABA_POST + guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    return res["guion"]


def test_tapping_a_stage_opens_a_sheet_with_one_action_and_the_closed_one_names_what_to_finish(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)   # stage 1 (36.3 km alone) done, 3.7 km into stage 2
    out = abrir(m, cl, "#viaje/mio", """
const fila = (id) => q(`.vo-fila[data-etapa="${id}"]`)[0];
const hoja = () => q("dialog.vo-hoja")[0];
const dice = () => hoja().textContent;
const inicio = [hoja().open, q(".vo-hueco").length, q(".vo-pista").length];
fila("bc_ensenada").click(); await asentar(5);
const hecha = [dice(), q("#vo-accion").map((b) => b.textContent), hoja().open];
fila("bc_catavina").click(); await asentar(5);
const cerrada = [dice(), q("#vo-accion").map((b) => b.textContent), q("#vo-accion")[0].getAttribute("aria-disabled")];
fila("bc_san_quintin").click(); await asentar(5);
const aqui = dice();
fila("bc_san_quintin").click(); await asentar(5);
return { inicio, hecha, cerrada, aqui, cierra: hoja().open, meta: texto(".vo-meta"), sub: texto(".vo-sub") };
""")
    assert out["inicio"] == [False, 0, 0]   # no reserved box and no hint: the page only has what it says
    assert out["hecha"][1] == ["Repetir"] and "Hecha" in out["hecha"][0] and "Solo: 36 km" in out["hecha"][0] and out["hecha"][2] is True
    assert out["cerrada"][1] == ["Termina primero San Quintín"] and out["cerrada"][2] == "true"
    assert "Vas en esta etapa" in out["aqui"] and "Repetir" not in out["aqui"] and out["cierra"] is False
    assert out["meta"].startswith("Tu meta: Cataviña, faltan ") and out["sub"] == "Etapa 2 de 9: San Quintín"


def test_an_open_stage_offers_to_do_it_with_the_version_and_posts_the_choice(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0, repite=True)   # repeating stage 1: stage 2 is open, half done, not the current one
    out = abrir(m, cl, "#viaje/mio", """
q('.vo-fila[data-etapa="bc_san_quintin"]')[0].click(); await asentar(5);
const botones = q("#vo-accion").map((b) => b.textContent);
const largo = texto("dialog.vo-hoja .vo-detalle");
q("#vo-version button").find((b) => b.dataset.id === "caminar").click(); await asentar(5);
const caminando = texto("dialog.vo-hoja .vo-detalle");
q("#vo-accion")[0].click(); await asentar(10);
return { botones, largo, caminando, registro, estado: q('.vo-fila[data-etapa="bc_san_quintin"]')[0].getAttribute("aria-label") };
""")
    assert out["botones"] == ["Hacer esta etapa"] and out["largo"].endswith("Solo: 64 km") and out["caminando"].endswith("Solo: 32 km")
    assert out["registro"] == [["/api/viaje/elegir", "csrf=" + out["registro"][0][1].split("=")[1].split("&")[0] + "&pais=baja_california&ruta=bc_san_quintin&version=caminar"]]
    assert out["estado"].startswith("San Quintín, A medias")


def test_at_a_goal_two_buttons_and_nothing_blocks(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=160.4 + 5)   # stages 1-3 done (the first goal) and 5 km into the next
    estado = cl.get("/api/viaje").json()["orden"]["viajes"][0]
    assert estado["llego_meta"] is True and estado["ruta_actual"] == "bc_guerrero_negro"
    out = abrir(m, cl, "#viaje/mio", """
const llego = [texto(".vo-llego h3"), texto(".vo-llego p"), q(".vo-llego button").map((b) => b.textContent)];
q("#vo-seguir")[0].click(); await asentar(10);
return { llego, registro, sigue: q(".vo-fila").length };
""")
    assert out["llego"][0] == "¡Llegaste a Cataviña!" and out["llego"][1].startswith("Tu siguiente meta: Santa Rosalía, a ")
    assert out["llego"][2] == ["Seguir a Santa Rosalía", "Otro viaje"]
    assert out["registro"][0][1].endswith("&pais=baja_california&ruta=bc_guerrero_negro&version=correr") and out["sigue"] == 9


def test_another_trip_and_back_work_from_the_screen_and_baja_starts_from_the_selector(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Elige", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    capturado = m.capturar(cl)
    capturado["/api/viaje?pais=yucatan"] = cl.get("/api/viaje?pais=yucatan").json()
    res = pintar(capturado, ["#viaje/mio"], guion=GRABA_POST + """
const opciones = () => q("#v-pais button").map((b) => b.textContent);
const mapas = () => q(".vo-mapa").length + q(".mg-caja").length;   // the one map (plain or layered)
const clasico = [opciones(), mapas()];
const sinTocar = [texto(".vo-t"), texto(".vo-falta"), q("#vo-empezar")[0].disabled];
q("#v-pais button").find((b) => b.textContent === "Baja California").click(); await asentar(10);
const tocado = [texto(".vo-t"), texto(".vo-falta")];
const arranque = [mapas(), texto(".vo-et .vo-detalle"), q("#vo-empezar").map((b) => b.textContent), opciones()];
const modos = [MAPA_GRANDE.ultimo.mode, q("#mg-cerca")[0].textContent];
q("#mg-cerca")[0].click();
modos.push(MAPA_GRANDE.ultimo.mode, q("#mg-cerca")[0].textContent);
q("#v-pais button")[0].click(); await asentar(10);
const otro = [mapas(), opciones()];
q("#v-pais button").find((b) => b.textContent === "Baja California").click(); await asentar(10);
const vuelve = [mapas(), q("#vo-empezar").length];
q("#vo-version button").find((b) => b.textContent === "Corriendo").click(); await asentar(10);
q("#vo-empezar")[0].click(); await asentar(10);
return { clasico, sinTocar, tocado, arranque, modos, otro, vuelve, registro };
""")
    assert res["errores"] == [], res["errores"]
    out = res["guion"]
    assert out["clasico"][0][-4:] == ["Baja California", "Camino de Santiago", "Península de Yucatán", "Países Bajos"]   # both ordered trips, in the registry order
    assert out["clasico"][1] == 1 and len(out["clasico"][0]) == 4   # it opens on an ordered trip: the old zones are not listed any more
    assert out["arranque"][0] == 1 and out["arranque"][1] == "Primera etapa, solo: 36 km" and out["arranque"][2] == ["Empezar este viaje"]
    assert out["sinTocar"] == ["Escoge un viaje", "Escoge un viaje y si vas a caminar o a correr", True]   # nothing tapped: the title invites, the line says what is missing
    assert out["tocado"] == ["Baja California", "Escoge si vas a caminar o a correr"]
    assert len(out["arranque"][3]) == 4
    assert out["otro"][0] == 1 and out["vuelve"] == [1, 1]
    assert out["modos"] == ["far", "Acercar", "near", "Ver todo"]   # a trip not started opens on the whole of it, and the same map comes closer
    assert out["registro"][0][1].endswith("&pais=baja_california&ruta=&version=correr")


# the answers of a choice and of the summary: `fail` = "post" | "summary" breaks that one
START = """
const asked = []; let fail = null;
const before = globalThis.fetch;
globalThis.fetch = (u, o) => {
  if (String(u).includes("/viaje/resumen")) {
    asked.push(String(u));
    return fail === "summary" ? Promise.reject(new Error("net")) : before(u, o);
  }
  if (o && o.method === "POST" && fail === "post") return Promise.reject(new Error("net"));
  return before(u, o);
};
const pick = async (trip = null) => {   // what a person taps before «Empezar» wakes up: the trip and how
  const chips = q("#v-pais button");
  (trip ? chips.find((b) => b.id === "v-pais-" + trip) : chips[0]).click(); await asentar(10);
  q("#vo-version button").find((b) => b.textContent === "Corriendo").click(); await asentar(10);
};
const start = async () => { const b = q("#vo-empezar")[0]; b.click(); b.click(); await asentar(80); };
const seen = () => ({ asked: asked.length, open: q(".resumen-capa").length, close: texto(".resumen-cerrar"),
  toast: q("#aviso-accion, .aviso-accion").filter((n) => !n.hidden).map((n) => n.textContent).join("") });
"""


@pytest.mark.parametrize("fail", [None, "post", "summary"])
def test_starting_a_trip_opens_its_summary_once_and_an_error_opens_nothing(web_ctx, fail):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Empieza", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    csrf = csrf_de(cl.get("/grupos/nuevo").text)
    captured = m.capturar(cl)
    captured[f"/api/viaje?pais={ZONA}"] = cl.get(f"/api/viaje?pais={ZONA}").json()
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": ZONA, "ruta": ""}).status_code == 200
    started = cl.get("/api/viaje").json()
    url = f"/api/viaje/resumen?pais={ZONA}"
    captured[url] = cl.get(url).json()
    res = pintar(captured, ["#viaje/mio"], guion=GRABA_POST + START + f"""
const chosen = {json.dumps(started)};
const post = globalThis.fetch;
globalThis.fetch = (u, o) => (o && o.method === "POST" && fail !== "post"
  ? Promise.resolve({{ ok: true, status: 200, json: () => Promise.resolve(chosen) }}) : post(u, o));
fail = {json.dumps(fail)};
await pick("baja_california");
await start();
return {{ ...seen(), url: asked[0] || null, button: q("#vo-empezar").length, pill: q(".mg-resumen").filter((n) => !n.hidden).length }};
""")
    assert res["errores"] == [], res["errores"]
    out = res["guion"]
    if fail == "post":
        assert out["asked"] == 0 and out["open"] == 0 and out["button"] == 1, out
        return
    assert out["asked"] == 1 and out["url"] == url and out["button"] == 0 and out["pill"] == 1, out
    if fail == "summary":
        assert out["open"] == 0 and out["toast"] == "", out
    else:
        assert out["open"] == 1 and out["close"] == "Saltar", out


def test_changing_stage_opens_nothing(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0, repite=True)
    out = abrir(m, cl, "#viaje/mio", START + """
q('.vo-fila[data-etapa="bc_san_quintin"]')[0].click(); await asentar(5);
q("#vo-accion")[0].click(); await asentar(40);
return seen();
""")
    assert out["asked"] == 0 and out["open"] == 0, out


def test_a_group_member_sees_who_may_choose_and_the_admin_confirms_the_change(web_ctx):
    from ayudas import post_grupos
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto", con_datos=True)
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    url = f"/api/grupos/{m.gid}/viaje/elegir"
    assert post_grupos(cl, url, pais=ZONA, ruta="").status_code == 200
    m.corre(uid, 25, 120.0, "g1")   # stage 1 (109 together) done: stage 2 under way, with 11 km
    m.capturar(cl)
    ruta = f"#juntos/{m.gid}/viaje"
    guion = """
const fila = (id) => q(`.vo-fila[data-etapa="${id}"]`)[0];
fila("bc_ensenada").click(); await asentar(5);
const hecha = [q("#vo-accion").map((b) => b.textContent), texto("dialog.vo-hoja .vo-detalle")];
fila("bc_san_quintin").click(); await asentar(5);
const aqui = texto("dialog.vo-hoja");
fila("bc_ensenada").click(); await asentar(5);
q("#vo-accion")[0].click(); await asentar(5);
const dialogo = q("dialog").at(-1);
const pregunta = [dialogo.querySelector("h3").textContent, dialogo.querySelector("p").textContent,
  [...dialogo.querySelectorAll(".boton")].map((b) => b.textContent), registro.length];
dialogo.querySelectorAll(".boton")[0].click(); await asentar(10);
return { hecha, aqui, pregunta, registro: registro.map((r) => r[1].replace(/^csrf=[^&]*&/, "")) };
"""
    ana = abrir(m, cl, ruta, guion)
    assert ana["hecha"] == [["Repetir"], "Hecha · Entre todos: 109 km"] and "Vas en esta etapa" in ana["aqui"]
    # a repeat leaves the km where they are
    assert ana["pregunta"][:2] == ["¿Cambiar de etapa?", "Es para todo el grupo (2 personas). Los 11 km que llevan en «San Quintín» se quedan guardados ahí, y «Tijuana a Ensenada» empieza a contar desde hoy."]
    assert ana["pregunta"][2:] == [["Sí, cambiar", "Cancelar"], 0] and ana["registro"] == ["pais=baja_california&ruta=bc_ensenada&version=correr"]
    de_beto = m.capturar(cb)
    de_beto[f"/api/grupos/{m.gid}/viaje"]["orden"]["viajes"][0]["puede_elegir"] = False   # Python's call: the first days of the stage have passed
    mi = pintar(de_beto, [ruta], guion=GRABA_POST + """
q('.vo-fila[data-etapa="bc_ensenada"]')[0].click(); await asentar(5);
return { botones: q("dialog.vo-hoja button").map((b) => b.textContent), quien: texto("dialog.vo-hoja .vo-quien"), version: q("#vo-version").length };
""")
    assert mi["errores"] == [] and mi["guion"]["botones"] == ["×", "▶ Ver la llegada a Ensenada"] and mi["guion"]["version"] == 0
    assert mi["guion"]["quien"] == "Solo quien administra el grupo puede cambiar de etapa. Pídeselo a Ana Prueba."


def test_starting_another_trip_with_one_under_way_asks_first_and_says_what_is_kept(web_ctx):
    """One tap used to move the whole group to another trip with no question (simulation 7)."""
    from ayudas import post_grupos
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, _ = m.persona("Beto", con_datos=True)
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert post_grupos(cl, f"/api/grupos/{m.gid}/viaje/elegir", pais=ZONA, ruta="").status_code == 200
    m.corre(uid, 25, 12.0, "g1")
    m.capturar(cl)
    out = abrir(m, cl, f"#juntos/{m.gid}/viaje", """
q("#v-pais-camino_santiago")[0].click(); await asentar(10);
const dormido = !!q("#vo-empezar")[0].disabled;
q("#vo-version button").find((b) => b.textContent === "Caminando").click(); await asentar(10);
const despierto = !q("#vo-empezar")[0].disabled;   // from a trip under way too: it never woke up (simulation 7)
q("#vo-empezar")[0].click(); await asentar(10);
const dialogo = q("dialog").at(-1);
const pregunta = [dialogo.querySelector("h3").textContent, dialogo.querySelector("p").textContent, registro.length];
dialogo.querySelectorAll(".boton")[1].click(); await asentar(10);
const cancelado = registro.length;
q("#vo-empezar")[0].click(); await asentar(10);
q("dialog").at(-1).querySelectorAll(".boton")[0].click(); await asentar(10);
return { dormido, despierto, pregunta, cancelado, registro: registro.map((r) => r[1].replace(/^csrf=[^&]*&/, "")) };
""")
    assert out["pregunta"] == ["¿Cambiar de viaje?", "Es para todo el grupo (2 personas). Dejan «Baja California»: lo que llevan ahí se queda guardado "
                               "y pueden volver cuando quieran.", 0]
    assert out["dormido"] is True and out["despierto"] is True
    assert out["cancelado"] == 0
    assert len(out["registro"]) == 1 and out["registro"][0].startswith("pais=camino_santiago&ruta=&version=")


def test_who_enters_a_group_mid_trip_reads_where_it_is(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert cl.post(f"/api/grupos/{m.gid}/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": ""}).status_code == 200
    capturado = m.capturar(cb)
    clave = f"/api/grupos/{m.gid}/viaje"
    capturado[clave]["orden"]["viajes"][0]["entraste"] = {"etapa": 5, "de": 9, "destino": "Santa Rosalía"}
    res = pintar(capturado, [f"#juntos/{m.gid}/viaje"], guion="""
return document.querySelectorAll(".vo-sub")[0].textContent;
""")
    assert res["errores"] == []
    assert res["guion"] == "Van en la etapa 5 de 9, rumbo a Santa Rosalía. Si llegan y saliste en el último mes, ganas ese sello."


def test_english_and_miles_say_the_same_things(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Mi", con_datos=True, unidades="mi")
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
        db.get(viajes_en_orden.Usuario, uid).idioma = "en" if hasattr(viajes_en_orden.Usuario, "idioma") else None
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": ""}).status_code == 200
    entrada = m.capturar(cl)
    res = pintar(entrada, ["#viaje/mio"], guion="""
const raiz = document.getElementById("vista-viaje");
return raiz.querySelectorAll(".vo-meta")[0].textContent;
""")
    assert res["errores"] == [] and re.fullmatch(r"Tu meta: Cataviña, faltan \d+(\.\d)? mi", res["guion"])


# ---- Hoy ----
def hoy(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("vistos.js", "viaje_hoy.js"))
    app = (SITE / "app.js").read_text(encoding="utf-8")
    ayuda = app[app.index("function textosOrdenHoy"):app.index("const viajeEnCurso")]
    r = subprocess.run(["node", "-"], input=HOY_DOM + ayuda + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


PIEZA = """
const lugares = [["Tijuana", 0, "pueblo", "salida"], ["Rosarito", 9, "playa", "paso"], ["Ensenada", 36.3, "blowhole", "sello"], ["San Vicente", 50, "x", "paso"],
  ["Colonet", 64, "x", "paso"], ["San Quintín", 100.3, "x", "sello"], ["El Rosario", 130, "x", "paso"], ["Cataviña", 160, "x", "fin"]]
  .map(([nombre, km, dibujo, tipo]) => ({ nombre, km, dibujo, tipo }));
const orden = (km, base = 0, extra = {}) => ({ ruta_id: "baja_california", ruta: "Cataviña", km, total: 160, foto: null, lugares, base,
  orden: { pieza: 1, piezas: 4, meta: { nombre: "Cataviña", km: 160 }, etapa: { n: 1, de: 9 } }, ...extra });
"""


@con_node
def test_hoy_the_piece_card_has_never_overlapping_drawings_and_only_two_names():
    r = hoy(PIEZA + """
const el = tarjeta();
VIAJE_HOY.pintar(el, orden(60), 7);
const svg = el.partes[".vr-dib"].childNodes.find((n) => n.tag === "svg");
const dibujos = svg.childNodes.filter((n) => n.tag === "g" && n.attrs.transform).map((n) => /translate\\(([\\d.]+) .*scale\\(([\\d.]+)\\)/.exec(n.attrs.transform).slice(1).map(Number));
const nombres = svg.childNodes.filter((n) => n.attrs && n.attrs.class === "vr-nom").map((n) => [n.textContent, n.attrs.visibility]);
console.log(JSON.stringify({ dibujos, nombres, titulo: el.partes[".vr-t"].textContent, falta: el.partes[".vr-falta"].textContent }));
""")
    xs = [d[0] for d in r["dibujos"]]
    assert len(xs) == 8 and all(b - a >= 56 * r["dibujos"][0][1] - 0.01 for a, b in zip(xs, xs[1:])) and 0 <= xs[0] and xs[-1] <= 320
    assert sorted(r["nombres"]) == [["Cataviña", "visible"], ["Colonet", "visible"]]   # the next place and the goal; nothing else
    assert r["titulo"] == "titulo" and r["falta"] == "falta"   # quiet: the texts of Python (the card builds them with the same helper)


@con_node
def test_hoy_the_run_since_last_seen_survives_a_stage_and_a_goal_in_between():
    r = hoy(PIEZA + """
const vistos2 = [];
const corre = (km, base, visto) => {
  for (const k of Object.keys(guardado)) delete guardado[k];
  if (visto !== null) anota("h:baja_california", String(visto));
  const el = tarjeta();
  cuadros.length = 0;
  VIAJE_HOY.pintar(el, orden(km, base), 7);
  ve(1);
  const primero = [];
  avanza(900, () => { primero.push(el.partes[".vr-t"].textContent); return null; });
  avanza(20000, () => null);
  return { corrio: primero.length > 0 && primero[0] !== "titulo", guardado: vio("h:baja_california") };
};
console.log(JSON.stringify({
  mismaPieza: corre(130, 0, 100),            // saw 100 of the trip, now 130 in the same piece: runs and saves 130
  cambioEtapa: corre(130, 0, 120),           // a stage changed in between: still runs
  otraPieza: corre(10, 160, 150),            // saw 150 (piece 1), now 10 into piece 2 (base 160 -> 170): runs from the start of the piece
  sinCambio: corre(130, 0, 130),             // nothing new: stays quiet
  primera: corre(130, 0, null),              // this phone never saw it: appears where it is
}));
""")
    assert r["mismaPieza"] == {"corrio": True, "guardado": "130"}
    assert r["cambioEtapa"] == {"corrio": True, "guardado": "130"}
    assert r["otraPieza"] == {"corrio": True, "guardado": "170"}
    assert r["sinCambio"]["corrio"] is False and r["primera"]["corrio"] is False


def test_a_row_of_the_menu_that_goes_inside_the_app_closes_the_menu(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=40.0)
    out = abrir(m, cl, "#viaje/mio", """
const menu = () => q("#menu-pop")[0];
const filas = [];
for (let i = 0; i < 6; i++) {
  q('#encabezado [aria-label="Menú"]')[0].click(); await asentar(3);
  const ligas = q("#menu-pop a, #menu-pop button");
  if (i >= ligas.length) break;
  const nombre = ligas[i].textContent;
  ligas[i].addEventListener("click", (ev) => ev.preventDefault());   // no real navigation in node
  ligas[i].click();
  document.toca("click", { target: ligas[i] });   // the fake DOM does not bubble: the page listens on the document
  await asentar(3);
  filas.push([nombre, menu().hidden]);
}
return { filas };
""")
    assert out["filas"] and all(cerrado for _, cerrado in out["filas"]), out["filas"]


def test_starting_a_trip_marks_neither_the_trip_nor_the_version_and_wakes_the_button_when_both_are_tapped(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Nada", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    res = pintar(m.capturar(cl), ["#viaje/mio"], guion=GRABA_POST + """
const marcados = (s) => q(s + " button").filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.textContent);
const apagado = () => !!q("#vo-empezar")[0].disabled;
const inicio = [marcados("#v-pais"), marcados("#vo-version"), apagado()];
q("#vo-version button").find((b) => b.textContent === "Caminando").click(); await asentar(10);
const soloVersion = [marcados("#v-pais"), marcados("#vo-version"), apagado()];
const primero = q("#v-pais button")[q("#v-pais button").length - 1].textContent;
q("#v-pais button").find((b) => b.textContent === primero).click(); await asentar(10);
const ambos = [marcados("#v-pais"), marcados("#vo-version"), apagado()];
return { inicio, soloVersion, ambos, primero };
""")
    assert res["errores"] == [], res["errores"]
    out = res["guion"]
    assert out["inicio"] == [[], [], True]   # nothing marked, «Empezar» asleep
    assert out["soloVersion"][1] == ["Caminando"] and out["soloVersion"][2] is True
    assert out["ambos"][0] == [out["primero"]] and out["ambos"][1] == ["Caminando"] and out["ambos"][2] is False


def test_a_trip_left_half_way_goes_on_with_one_tap_and_keeps_its_version(web_ctx):
    """Going back to a trip already chosen asks nothing again: «Seguir este viaje» was asleep until Corriendo/Caminando was tapped (simulation 7)."""
    m, cl = persona_en_baja(web_ctx, km=5.0)
    csrf = csrf_de(cl.get("/grupos/nuevo").text)
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": "camino_santiago", "ruta": ""}).status_code == 200
    out = abrir(m, cl, "#viaje/mio", """
q("#v-pais button").find((b) => b.textContent === "Baja California").click(); await asentar(10);
const b = q("#vo-empezar")[0];
const marcados = q("#vo-version button").filter((x) => x.getAttribute("aria-pressed") === "true").map((x) => x.textContent);
return { boton: b.textContent, apagado: !!b.disabled, marcados };
""")
    assert out == {"boton": "Seguir este viaje", "apagado": False, "marcados": ["Corriendo"]}
