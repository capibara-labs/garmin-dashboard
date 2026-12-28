// The loader of the postcard screen (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 7): postal.js is only asked for when somebody opens one.

let cargandoPostal = null;
/** Asks for everything the postcard screen draws with; the drawings of each country are an extra (without them: the generic scene). */
function cargarPostal() {
  if (typeof POSTAL !== "undefined") return Promise.resolve();
  if (cargandoPostal) return cargandoPostal;
  const liga = (id) => document.getElementById(id);
  const hoja = liga("dif-postal-css");
  if (hoja && !liga("postal-css")) {
    document.head.append(
      h("link", { rel: "preload", as: "font", type: "font/woff2", crossorigin: "anonymous", href: "fuentes/Caveat-latin.woff2" }),
      h("link", { rel: "stylesheet", href: hoja.getAttribute("href"), id: "postal-css" }));
  }
  const pide = (id, falta) => () => (falta() && liga(id) ? pedirGuion(liga(id)) : null);
  const fondos = ["yucatan", "holanda", "camino-primitivo", "baja-california"];
  cargandoPostal = Promise.resolve()
    .then(pide("dif-vestuario-js", () => typeof VESTUARIO === "undefined" && typeof CORREDOR === "undefined"))
    .catch(() => null)
    .then(pide("dif-corredor-js", () => typeof CORREDOR === "undefined"))
    .then(pide("dif-viaje-dibujos-js", () => typeof DIBUJOS === "undefined"))
    .then(pide("dif-escenas-js", () => typeof ESCENAS === "undefined"))
    .then(() => Promise.all(fondos.map((zona) => Promise.resolve(pide(`dif-escenas-${zona}-js`, () => true)()).catch(() => null))))
    .then(pide("dif-postal-js", () => typeof POSTAL === "undefined"))
    .catch((error) => {
      cargandoPostal = null;
      throw error;
    });
  return cargandoPostal;
}

/** Opens the postcard `id` (`<trip>/<stage>/<key>[/<place>]`); `ops` as in POSTAL.abrir. */
function abrirPostal(id, ops = {}) {
  return cargarPostal()
    .then(() => POSTAL.abrir(id, ops))
    .catch(() => avisarAccion(T("sitio.postal.error_red"), true));
}
