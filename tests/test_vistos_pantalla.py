"""What was already seen, on the site (site/vistos.js): the account's memory between phones, the queue without network, the one-time upload
of a phone's old memory and the old copy of data.json (node, minimal DOM)."""
import json

from test_sitio_arte import SITE, con_node
from test_sitio_celebra_hoy import _node
from test_sitio_viaje import _tarjeta_hoy
from test_web_salir import _sw

# The page has a CSRF token and the server keeps the account's marks: `red` is what it answers (0 = no network); `envios` what it got.
SERVIDOR = """
const fuentes = %s;
appNodo.dataset = { csrf: "tok" };
let red = 200, rechaza = () => false;
const cuentaServidor = {}, envios = [];
globalThis.fetch = async (url, opciones) => {
  const cambios = JSON.parse(opciones.body.get("cambios"));
  envios.push({ url, n: cambios.length, ks: cambios.map((c) => c.k), keepalive: opciones.keepalive, csrf: opciones.body.get("csrf") });
  if (red === 0) throw new Error("sin red");
  if (red !== 200) return { status: red };
  if (cambios.some(rechaza)) return { status: 422 };
  for (const c of cambios) {
    const m = cuentaServidor[c.k] || ["2026-11-25", null, null];
    cuentaServidor[c.k] = [m[0], m[1] || (c.cerrada ? "2026-11-25" : null), c.valor !== undefined ? c.valor : m[2]];
  }
  return { status: 200 };
};
const respira = async () => { for (let i = 0; i < 300; i++) await Promise.resolve(); };
const pasa = async (ms) => { avanza(ms); await respira(); };
const foto = () => JSON.parse(JSON.stringify(cuentaServidor));
const pagina = () => { hoyNodo.hijos = []; viajeNodo.hijos = []; [hoyNodo, viajeNodo].forEach((n) => n.append(new Nodo("section")));
  const [v, c] = (0, eval)(fuentes + ";[VISTOS, CELEBRA_HOY]"); return { v, c }; };
/** Another phone of the same account: empty storage and the data.json of now. */
const otroTelefonoDeLaCuenta = () => { globalThis.localStorage = new Almacen(); vistos = { subido: true, marcas: foto() }; return pagina(); };
const cola = () => JSON.parse(localStorage.getItem("vistos-cola-7") || "[]");
const entra = (p, d) => { ver(hoyNodo); p.c.pintar(d); };
(async () => {
"""


def _correr(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("vistos.js", "celebra_hoy.js"))
    return _node(SERVIDOR % json.dumps(fuente) + js + "\n})();")


@con_node
def test_closed_on_one_phone_it_does_not_show_on_another():
    r = _correr("""
const s = ses("sesion:2026-11-25:0"), res = [];
let p = pagina();
entra(p, datos()); await pasa(1100);                      // a brand new account: only notes what there is
res.push(tarjetas().length, Object.keys(cuentaServidor).sort());
entra(p, datos(s)); await pasa(1100); res.push(tarjetas().length);
cerrar(tarjetas()[0]); await pasa(1100);
res.push(!!cuentaServidor["c:sesion:2026-11-25:0"][1], cola(), envios.every((e) => e.url === "/api/vistos" && e.keepalive && e.csrf === "tok"));
p = otroTelefonoDeLaCuenta(); entra(p, datos(s)); await pasa(3000); res.push(tarjetas().length);
console.log(JSON.stringify(res));
""")
    assert r == [0, ["i:cuerpo", "i:hoy", "i:subido"], 1, True, [], True, 0]


@con_node
def test_a_new_account_notes_what_there_is_without_celebrating():
    r = _correr("""
const s = ses("sesion:2026-11-25:0"), p = pagina();
entra(p, datos(s)); await pasa(3000);
console.log(JSON.stringify([tarjetas().length, !!cuentaServidor["c:sesion:2026-11-25:0"][1]]));
""")
    assert r == [0, True]


@con_node
def test_without_network_it_stays_queued_and_goes_with_the_next_load():
    r = _correr("""
const s = ses("sesion:2026-11-25:0"), res = [];
let p = pagina();
entra(p, datos()); await pasa(1100);
red = 0;
entra(p, datos(s)); await pasa(1100); cerrar(tarjetas()[0]); await pasa(1100);
res.push(cola().map((c) => [c.k, !!c.cerrada]), !!(cuentaServidor["c:sesion:2026-11-25:0"] || [])[1]);
for (const estado of [401, 403, 429, 503]) { red = estado; p = pagina(); vistos = { marcas: foto() }; entra(p, datos(s)); await pasa(1100); res.push(cola().length, tarjetas().length); }
red = 200; p = pagina(); vistos = { marcas: foto() }; entra(p, datos(s)); await pasa(1100);
res.push(cola(), !!cuentaServidor["c:sesion:2026-11-25:0"][1], tarjetas().length);
console.log(JSON.stringify(res));
""")
    assert r[:2] == [[["c:sesion:2026-11-25:0", True]], False]
    assert r[2:10] == [1, 0] * 4   # kept, and what was closed here stays closed
    assert r[10:] == [[], True, 0]


@con_node
def test_an_old_phone_uploads_its_memory_once_in_batches_of_fifty():
    r = _correr("""
const hoy = Object.fromEntries(Array.from({ length: 60 }, (_, i) => [`sesion:2026-11-20:${i}`, "2026-11-20"]));
localStorage.setItem("celebrado-7", JSON.stringify({ hoy, viajes: { "p-progreso-ida-1": 1 }, cuerpo: "2026-11-10",
  primera: { "record:1000:2026-11-24": "2026-11-24" } }));
localStorage.setItem("viaje-km-7-p-yucatan_orden", JSON.stringify({ e: "yu_izamal", km: 12.5 }));
localStorage.setItem("viaje-km-7-g3-yucatan-regreso", "40");
localStorage.setItem("viaje-km-70-p-yucatan_orden", "9");          // another account of this phone
localStorage.setItem("viaje-hoy-7-g3-yu_izamal", "8");
localStorage.setItem("encontradas-7", JSON.stringify(["yucatan|iguana", "¿raro?"]));
localStorage.setItem("viaje-orden-llegadas-yucatan_orden", JSON.stringify(["yu_progreso-1"]));
localStorage.setItem("monito-menu-visto", "1");
let p = pagina();
entra(p, datos()); await pasa(1100); await pasa(1100);
const subido = foto(), tandas = envios.map((e) => e.n), antes = envios.length;
p = pagina(); vistos = { subido: true, marcas: foto() }; entra(p, datos()); await pasa(3000);
const otra_vez = envios.length - antes;
llave = 9; vistos = { subido: false, marcas: {} }; const n = envios.length;   // another account on the same phone
p = pagina(); entra(p, datos()); await pasa(1100);
console.log(JSON.stringify({ subido, tandas, otra_vez, otra_cuenta: envios.slice(n).flatMap((e) => e.ks).sort() }));
""")
    s = r["subido"]
    assert max(r["tandas"]) == 50 and len(r["tandas"]) == 2 and r["otra_vez"] == 0
    assert all(s[f"c:sesion:2026-11-20:{i}"][1] for i in range(60)) and s["c:p-progreso-ida-1"][1] and s["i:subido"][1] and s["i:hoy"][1]
    assert "c:record:1000:2026-11-24" in s and s["i:cuerpo"][2] == "2026-11-10"
    assert s["m:p:yucatan_orden"][2] == "yu_izamal:12.5" and s["m:g3:yucatan-regreso"][2] == "40" and s["h:g3-yu_izamal"][2] == "8"
    assert "v:yucatan|iguana" in s and s["i:llegada:yucatan_orden:yu_progreso-1"][1] and s["i:monito-menu"][1]
    assert not [k for k in s if "raro" in k or k.startswith("m:0")] and "9" not in [m[2] for m in s.values()]
    assert r["otra_cuenta"] == ["i:cuerpo", "i:hoy", "i:subido"]   # nothing of the first account, nor the phone's old marks again


@con_node
def test_a_refused_batch_goes_one_by_one_once_and_drops_what_is_refused():
    r = _correr("""
rechaza = (c) => c.k === "i:mala";
const p = pagina();
p.v.marcar("i:buena", { cerrada: true }); p.v.marcar("i:mala", { cerrada: true }); p.v.marcar("h:x", { valor: "http://no" });
await pasa(1100);
console.log(JSON.stringify([envios.map((e) => e.ks), cola(), Object.keys(cuentaServidor).sort(), cuentaServidor["h:x"][2]]));
""")
    enviados, cola, guardadas, valor = r
    assert enviados[0] == ["i:subido", "i:buena", "i:mala", "h:x"] and [len(x) for x in enviados[1:]] == [1, 1, 1, 1]
    assert cola == [] and guardadas == ["h:x", "i:buena", "i:subido"] and valor is None


@con_node
def test_marks_the_first_day_stays_and_the_last_value_wins():
    r = _correr("""
vistos = { marcas: { "m:p:x": ["2026-11-01", null, "a:1"], "i:ya": ["2026-11-01", "2026-11-02", null] } };
const p = pagina(), res = [p.v.leer("m:p:x"), p.v.leer("i:nada")];
p.v.marcar("m:p:x", { valor: "a:2" }); p.v.marcar("i:ya", { cerrada: true }); p.v.recibir(["v:yucatan|iguana"]);
p.v.marcar("v:yucatan|iguana"); res.push(p.v.leer("m:p:x"), p.v.claves("v:"));
await pasa(1100);
res.push(envios.flatMap((e) => e.ks));
console.log(JSON.stringify(res));
""")
    assert r == [{"primera": "2026-11-01", "cerrada": None, "valor": "a:1"}, None, {"primera": "2026-11-01", "cerrada": None, "valor": "a:2"},
                 ["v:yucatan|iguana"], ["i:subido", "m:p:x"]]


@con_node
def test_an_old_copy_of_the_data_opens_nothing_and_notes_nothing():
    r = _correr("""
const s = ses("sesion:2026-11-25:0"), p = pagina(), res = [];
p.v.respuesta({ headers: { get: (h) => (h === "X-Copia" ? "1" : null) } });
entra(p, datos(s)); await pasa(3000);
res.push(tarjetas().length, Object.keys(cuentaServidor));
p.v.respuesta({ headers: { get: () => null } });
vistos = { marcas: { "i:hoy": ["2026-11-01", "2026-11-01", null] } };
entra(p, datos(s)); await pasa(1100); res.push(tarjetas().length);
console.log(JSON.stringify(res));
""")
    assert r == [0, ["i:subido"], 1]   # the phone's old memory goes up all the same


@con_node
def test_coach_and_catalog_never_send_and_blocked_storage_does_not_break():
    r = _correr("""
const s = ses("sesion:2026-11-25:0"), res = [];
vistos = null;                                            // no `ui.vistos`: the coach, /diseno
let p = pagina(); entra(p, datos()); await pasa(1100); entra(p, datos(s)); await pasa(1100);
cerrar(tarjetas()[0]); await pasa(3000); res.push(envios.length, cola());
llave = null; p = pagina(); entra(p, datos(s)); await pasa(3000); res.push(envios.length, tarjetas().length);
llave = 7; vistos = { marcas: {} }; falla.leer = true; falla.guardar = true;
p = pagina(); entra(p, datos()); await pasa(1100); entra(p, datos(s)); await pasa(1100);
res.push(tarjetas().length);
cerrar(tarjetas()[0]); await pasa(1100); res.push(!!cuentaServidor["c:sesion:2026-11-25:0"][1]);
console.log(JSON.stringify(res));
""")
    assert r == [0, [], 0, 0, 1, True]


@con_node
def test_the_copy_the_service_worker_hands_out_without_network_says_so():
    r = _sw("""
red = async () => new Response("{}", { status: 200 });
await pedir("/data.json");
const pide = async () => { let respuesta; const esperas = [];
  oyentes.fetch({ request: { method: "GET", url: O + "/data.json" }, respondWith: (p) => { respuesta = p; }, waitUntil: (p) => esperas.push(p) });
  return (await respuesta).headers.get("X-Copia"); };
out.fresca = await pide(); sinRed(); out.copia = await pide();
""")
    assert r == {"fresca": None, "copia": "1"}


def test_the_site_loads_it_before_the_celebrations():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert html.index('src="vistos.js"') < html.index('src="celebra_hoy.js"')
    assert "VISTOS.respuesta(resp)" in (SITE / "vistas.js").read_text(encoding="utf-8")


@con_node
def test_the_hoy_card_does_not_run_again_on_another_phone_and_an_old_copy_touches_nothing():
    r = _tarjeta_hoy("""
const marcas = {};
delaCuenta.vistos = { subido: true, marcas };
const pinta = (km) => { const n = cuadros.length; const el = tarjeta(); VIAJE_HOY.pintar(el, viaje(km), 7); ve(1); const corrio = cuadros.length > n;
  avanza(20000); return corrio; };
const otroTelefono = () => Object.keys(guardado).forEach((k) => delete guardado[k]);
const primera = [pinta(12), marcas["h:progreso"][2]];          // first time: where it is, noted
const avanza_ = [pinta(23), marcas["h:progreso"][2]];          // new km: runs once
otroTelefono();
const otro = pinta(23);                                        // the account already saw it
const menos = [pinta(20), marcas["h:progreso"][2]];            // a correction down: still, noted lower, no repeat
const otraVez = pinta(20);
VISTOS.respuesta({ headers: { get: () => "1" } });
const copia = [pinta(30), marcas["h:progreso"][2]];
console.log(JSON.stringify({ primera, avanza_, otro, menos, otraVez, copia }));
""")
    assert r == {"primera": [False, "12"], "avanza_": [True, "23"], "otro": False, "menos": [False, "20"], "otraVez": False,
                 "copia": [False, "20"]}
