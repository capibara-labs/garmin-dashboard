"""Copia local de Tu viaje y de las fotos (base.js COPIA / cargarConCopia / FOTOS, componentes.js conBrillo), con node:
primera vez, misma huella, huella nueva y fallo, para el viaje y para una foto; y que una copia es de una cuenta, caduca y se borra."""
import json
import re
import subprocess

from test_sitio_arte import DOM, SITE, con_node

PREAMBULO = """
class Almacen { constructor() { this.d = {}; } get length() { return Object.keys(this.d).length; } key(i) { return Object.keys(this.d)[i] ?? null; }
  getItem(k) { return k in this.d ? this.d[k] : null; } setItem(k, v) { this.d[k] = String(v); } removeItem(k) { delete this.d[k]; } }
globalThis.localStorage = new Almacen();
let usuario = "ana";
const ui = () => ({ usuario });
globalThis.navigator = { onLine: true };
let respuestas = [];
let pedidos = [];
globalThis.fetch = async (url, op) => {
  pedidos.push({ url, inm: (op.headers || {})["If-None-Match"] || null });
  const r = respuestas.shift();
  if (r.cuelga) throw new Error("red");
  return { status: r.status, ok: r.status >= 200 && r.status < 300, headers: { get: (k) => (k.toLowerCase() === "etag" ? r.etag || null : null) },
    json: async () => r.json, clone() { return this; } };
};
const registro = [];
const opciones = (extra = {}) => ({ url: "/api/viaje", clave: "p", cambiar: false,
  pintarCopia: (j) => registro.push(["copia", j]), pintarFresco: (j, hubo) => registro.push(["fresco", j, hubo]),
  alActualizar: (on) => registro.push(["aro", on]), alFallar: () => registro.push(["fallo"]), ...extra });
"""


def _node(js, archivos=("base.js",)):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in archivos)
    r = subprocess.run(["node", "-"], input=DOM + fuente + PREAMBULO + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_primera_vez_no_hay_copia_se_pide_y_se_guarda():
    r = _node("""
(async () => {
  respuestas = [{ status: 200, etag: '"a"', json: { km: 1 } }];
  const como = await cargarConCopia(opciones());
  console.log(JSON.stringify({ como, registro, inm: pedidos[0].inm, guardada: COPIA.leer("p").etag }));
})();
""")
    assert r["como"] == "nuevo" and r["inm"] is None and r["guardada"] == '"a"'
    assert r["registro"] == [["fresco", {"km": 1}, False], ["aro", False]]   # nada de copia ni de aro la primera vez


@con_node
def test_misma_huella_pinta_la_copia_pide_con_if_none_match_y_no_repinta():
    r = _node("""
(async () => {
  COPIA.guardar("p", '"a"', { km: 1 });
  respuestas = [{ status: 304, etag: '"a"' }];
  const como = await cargarConCopia(opciones());
  console.log(JSON.stringify({ como, registro, inm: pedidos[0].inm }));
})();
""")
    assert r["como"] == "igual" and r["inm"] == '"a"'
    assert r["registro"] == [["copia", {"km": 1}], ["aro", False]]   # la copia una vez; ningún fresco, ningún repintado


@con_node
def test_huella_nueva_pinta_la_copia_luego_la_nueva_y_guarda_la_nueva():
    r = _node("""
(async () => {
  COPIA.guardar("p", '"a"', { km: 1 });
  respuestas = [{ status: 200, etag: '"b"', json: { km: 2 } }];
  const como = await cargarConCopia(opciones());
  console.log(JSON.stringify({ como, registro, guardada: COPIA.leer("p") }));
})();
""")
    assert r["como"] == "nuevo" and r["registro"] == [["copia", {"km": 1}], ["fresco", {"km": 2}, True], ["aro", False]]
    assert r["guardada"]["etag"] == '"b"' and r["guardada"]["json"] == {"km": 2}


@con_node
def test_fallo_o_sin_red_la_copia_se_queda_y_el_aro_se_va_pero_un_404_la_borra():
    r = _node("""
(async () => {
  COPIA.guardar("p", '"a"', { km: 1 });
  respuestas = [{ cuelga: true }];
  const como = await cargarConCopia(opciones());
  const queda = COPIA.leer("p") !== null;
  respuestas = [{ status: 500 }];
  const como500 = await cargarConCopia(opciones());
  respuestas = [{ status: 404 }];
  let error404 = null;
  try { await cargarConCopia(opciones()); } catch (e) { error404 = e.status; }
  console.log(JSON.stringify({ como, queda, como500, error404, despues: COPIA.leer("p"), registro }));
})();
""")
    assert r["como"] == "copia" and r["queda"] and r["como500"] == "copia"
    assert r["error404"] == 404 and r["despues"] is None   # el viaje ya no se puede ver: la copia se borra
    assert ["fallo"] in r["registro"] and r["registro"][-1] == ["aro", False]


@con_node
def test_sin_copia_el_fallo_se_propaga_para_el_error_con_reintentar():
    r = _node("""
(async () => {
  respuestas = [{ cuelga: true }];
  let malo = false;
  try { await cargarConCopia(opciones()); } catch (e) { malo = true; }
  console.log(JSON.stringify({ malo }));
})();
""")
    assert r["malo"] is True


@con_node
def test_una_copia_es_de_una_cuenta_caduca_cambia_con_la_version_y_se_borra():
    r = _node("""
COPIA.guardar("p", '"a"', { km: 1 });
const propia = COPIA.leer("p") !== null;
usuario = "beto";
const ajena = COPIA.leer("p");   // otra cuenta: ni se lee ni se queda
usuario = "ana";
const trasAjena = COPIA.leer("p");
COPIA.guardar("p", '"a"', { km: 1 });
const k = Object.keys(localStorage.d).find((x) => x.startsWith("copiaViaje:"));
const c = JSON.parse(localStorage.d[k]);
localStorage.d[k] = JSON.stringify({ ...c, t: Date.now() - 15 * 24 * 3600 * 1000 });
const vieja = COPIA.leer("p");
COPIA.guardar("p", '"a"', { km: 1 });
localStorage.d[k] = JSON.stringify({ ...JSON.parse(localStorage.d[k]), ver: "v1" });
const otraVersion = COPIA.leer("p");
for (let i = 0; i < 7; i++) COPIA.guardar("g" + i, '"x"', { i });
const cuantas = Object.keys(localStorage.d).filter((x) => x.startsWith("copiaViaje:")).length;
localStorage.setItem("fotosVistas", "{}");
COPIA.borrarTodas();
console.log(JSON.stringify({ propia, ajena, trasAjena, vieja, otraVersion, cuantas, quedan: Object.keys(localStorage.d) }));
""")
    assert r["propia"] and r["ajena"] is None and r["trasAjena"] is None and r["vieja"] is None and r["otraVersion"] is None
    assert r["cuantas"] == 4 and r["quedan"] == []   # a lo más unas pocas, y salir las borra todas (y las fotos recordadas)


@con_node
def test_la_copia_no_celebra_ni_avisa_y_con_escenas_se_pide_completa():
    r = _node("""
(async () => {
  const j = { ruta: { escenas: { salida: "s" }, km: 3 }, pasaporte: { hojas: [{ sellos: [{ id: 1, reciente: true, escenas: { llegada: "x" } }] }] }, vacio: { escenas: {} } };
  COPIA.guardar("p", '"a"', j);
  respuestas = [{ status: 200, etag: '"a"', json: j }];
  const como = await cargarConCopia(opciones());
  console.log(JSON.stringify({ tiene: COPIA.tieneUnaVez(j), limpio: COPIA.sinUnaVez(j), inm: pedidos[0].inm, como, registro }));
})();
""")
    assert r["tiene"] is True and r["inm"] is None and r["como"] == "nuevo"   # con escenas pendientes no hay 304: llega completa y se repinta con ellas
    assert "escenas" not in json.dumps(r["limpio"]) and "reciente" not in json.dumps(r["limpio"]) and r["limpio"]["ruta"]["km"] == 3
    assert r["registro"][0][0] == "copia" and "escenas" not in json.dumps(r["registro"][0][1]) and "escenas" in json.dumps(r["registro"][1][1])


FOTO = """
class Img { constructor() { this.attrs = {}; this.ev = {}; this.complete = false; this.naturalWidth = 0; }
  getAttribute(k) { return this.attrs[k] ?? null; } setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(n, f) { (this.ev[n] = this.ev[n] || []).push(f); } dispara(n) { (this.ev[n] || []).forEach((f) => f()); } set src(v) { this.attrs.src = v; Img.todas.push(this); } }
Img.todas = [];
globalThis.Image = Img;
const caja = () => { const c = new Nodo("span"); return c; };
const fotoCon = (url) => { const i = new Img(); i.attrs.src = url; return i; };
"""


@con_node
def test_foto_primera_vez_con_brillo_misma_direccion_nada_nuevo_direccion_nueva_deja_la_vieja_y_si_falla_se_queda():
    archivos = ("base.js", "iconos.js", "componentes.js")
    r = _node(FOTO + """
const clases = (c) => c.attrs.class || "";
// primera vez: sin foto vista, el brillo de siempre
let c1 = caja(); let i1 = fotoCon("/perfil/foto/7?v=aaa");
dsShared.conBrillo(c1, i1);
const primera = { brillo: clases(c1).includes("av-cargando"), vista: FOTOS.vista("7") };
i1.dispara('load');   // llegó: se recuerda su dirección
const recordada = FOTOS.vista("7");
// la misma dirección: se queda, no se pide otra
let c2 = caja(); let i2 = fotoCon("/perfil/foto/7?v=aaa"); const antes = Img.todas.length;
dsShared.conBrillo(c2, i2);
const misma = { src: i2.attrs.src, nuevas: Img.todas.length - antes };
// dirección nueva: la vieja sigue visible mientras carga la nueva aparte; al cargar se cambia
let c3 = caja(); let i3 = fotoCon("/perfil/foto/7?v=bbb");
dsShared.conBrillo(c3, i3);
const nueva = Img.todas[Img.todas.length - 1];
const durante = { src: i3.attrs.src, precarga: nueva.attrs.src };
nueva.dispara('load');
const despues = { src: i3.attrs.src, vista: FOTOS.vista("7") };
// falla la nueva: se queda la vieja y la dirección recordada no cambia
let c4 = caja(); let i4 = fotoCon("/perfil/foto/7?v=ccc");
dsShared.conBrillo(c4, i4);
Img.todas[Img.todas.length - 1].dispara('error');
const fallo = { src: i4.attrs.src, vista: FOTOS.vista("7"), aro: clases(c4).includes("av-act") };
console.log(JSON.stringify({ primera, recordada, misma, durante, despues, fallo }));
""", archivos)
    assert r["primera"] == {"brillo": True, "vista": None} and r["recordada"] == "/perfil/foto/7?v=aaa"
    assert r["misma"]["src"] == "/perfil/foto/7?v=aaa" and r["misma"]["nuevas"] == 0
    assert r["durante"] == {"src": "/perfil/foto/7?v=bbb".replace("bbb", "aaa"), "precarga": "/perfil/foto/7?v=bbb"}
    assert r["despues"] == {"src": "/perfil/foto/7?v=bbb", "vista": "/perfil/foto/7?v=bbb"}
    assert r["fallo"] == {"src": "/perfil/foto/7?v=bbb", "vista": "/perfil/foto/7?v=bbb", "aro": False}


def test_la_version_del_sitio_de_la_copia_es_la_del_service_worker():
    sw = (SITE / "sw.js").read_text(encoding="utf-8")
    base = (SITE / "base.js").read_text(encoding="utf-8")
    assert re.search(r'VERSION = "(v\d+)"', sw).group(1) == re.search(r'VERSION_SITIO = "(v\d+)"', base).group(1)


@con_node
def test_la_precarga_pide_solo_si_la_copia_es_vieja_y_nunca_con_ahorro_de_datos():
    r = _node("""
(async () => {
  const sal = {};
  respuestas = [{ status: 200, etag: '"a"', json: { km: 1 } }];
  sal.sinCopia = await precargarViaje("/api/grupos/3/viaje", "g3");
  sal.guardada = COPIA.leer("g3") !== null;
  sal.reciente = await precargarViaje("/api/grupos/3/viaje", "g3");   // recién guardada: no pide
  const k = Object.keys(localStorage.d).find((x) => x.startsWith("copiaViaje:g3"));
  localStorage.d[k] = JSON.stringify({ ...JSON.parse(localStorage.d[k]), t: Date.now() - 11 * 60 * 1000 });
  respuestas = [{ status: 304, etag: '"a"' }];
  sal.vieja = await precargarViaje("/api/grupos/3/viaje", "g3");
  sal.inm = pedidos[1].inm;
  sal.renovada = Date.now() - JSON.parse(localStorage.d[k]).t < 5000;
  navigator.connection = { saveData: true };
  localStorage.d[k] = JSON.stringify({ ...JSON.parse(localStorage.d[k]), t: 0 });
  sal.ahorro = await precargarViaje("/api/grupos/3/viaje", "g3");
  sal.pedidos = pedidos.length;
  console.log(JSON.stringify(sal));
})();
""")
    assert r == {"sinCopia": "guardada", "guardada": True, "reciente": "reciente", "vieja": "igual", "inm": '"a"', "renovada": True, "ahorro": "no", "pedidos": 2}
