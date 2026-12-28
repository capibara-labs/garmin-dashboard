// The postcards before one is opened (docs/PLAN_POSTALES_Y_RESUMEN.md, phases 7 and 8): the loader of the postcard screen (postal.js is
// only asked for when somebody opens one) and the card that keeps a new postcard on Hoy and on the list of Viajes for a week.
// Python decides which ones (`ui.postales`); what was opened or dismissed is remembered on the account (`p:<id>`, vistos.js).
// The card is not part of the celebration queue (celebra_hoy.js): that one shows one card at a time.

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

const POSTAL_HOY = (() => {
  let nodo = null;
  let huella = "";
  let pidiendo = false;
  let desplegada = false;   // several postcards start closed: one row, opened by a tap

  const marca = (id) => VISTOS.leer(`p:${id}`) || {};
  const todas = () => (typeof ui === "function" ? ui() : {}).postales || [];
  const pendientes = () => todas().filter((postal) => !marca(postal.id).cerrada);
  const estaAbierta = (postal) => postal.abierta || marca(postal.id).valor === "abierta";

  const dibujar = () => {
    if (!nodo) return;
    if (typeof DIBUJOS !== "undefined") {
      nodo.querySelectorAll(".ph-dib").forEach((svg) => { svg.innerHTML = DIBUJOS.dib(svg.dataset.dibujo); });
      return;
    }
    const liga = document.getElementById("dif-viaje-dibujos-js");
    if (pidiendo || !liga) return;
    pidiendo = true;
    pedirGuion(liga).then(dibujar).catch(() => null).then(() => { pidiendo = false; });
  };
  const quitar = () => {
    if (nodo) nodo.remove();
    nodo = null;
    huella = "";
  };
  const descartar = (lista) => {
    lista.forEach((postal) => VISTOS.marcar(`p:${postal.id}`, { cerrada: true }));
    quitar();
  };
  const miniatura = (postal) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "-30 -46 60 52");
    svg.setAttribute("class", "ph-dib");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("data-dibujo", postal.dibujo);
    return svg;
  };
  const renglon = (postal, sola) => {
    const titulo = sola ? postal.titulo : postal.lugar;
    const boton = h("button", { type: "button", class: "ph-abrir", "data-postal": postal.id }, miniatura(postal),
      h("span", { class: "ph-texto" }, h("b", {}, titulo), h("span", {}, postal.de)),
      h("span", { class: "ph-punto", role: "img", "aria-label": T("sitio.postal.hoy_nueva") }));
    boton.addEventListener("click", () => abrirPostal(postal.id, { volver: boton, alCerrar: actualizarPuntos }));
    const sigue = postal.sigue ? h("a", { class: "ph-sigue", href: postal.sigue }, T("sitio.postal.hoy_sigue")) : null;
    return h("div", { class: "ph-renglon" }, boton, sigue);
  };
  /** «Izamal y Hoctún», «Izamal, Hoctún y Tixkokob», «Izamal, Hoctún y 3 más»: never more than two names plus the count. */
  const lugares = (lista) => {
    const nombres = lista.map((postal) => postal.lugar);
    if (nombres.length <= 3) {
      const antes = nombres.slice(0, -1).join(", ");
      return nombres.length === 1 ? nombres[0] : T("sitio.postal.firma_y", { a: antes, b: nombres[nombres.length - 1] });
    }
    return T("sitio.postal.firma_mas", { nombres: nombres.slice(0, 2).join(", "), n: nombres.length - 2 });
  };
  /** The notice goes away on the day of the newest one (Python sends the newest first); the postcards stay in the Passport. */
  const nota = (lista) => {
    const clave = lista.length === 1 ? "sitio.postal.hoy_nota" : "sitio.postal.hoy_nota_varias";
    return h("p", { class: "ph-nota" }, T(clave, { dia: lista[0].hasta }));
  };
  const armar = (lista) => {
    const sola = lista.length === 1;
    const quita = h("button", { type: "button", class: "ph-quitar", "aria-label": T("sitio.postal.hoy_quitar") }, "✕");
    quita.addEventListener("click", () => descartar(lista));
    if (sola) return h("section", { class: "ph-card ancha ph-sola" }, renglon(lista[0], true), nota(lista), quita);
    const cuantas = T("sitio.postal.hoy_varias", { n: lista.length });
    const dentro = h("div", { class: "ph-lista", hidden: !desplegada }, ...lista.map((p) => renglon(p, false)), nota(lista));
    const resumen = h("button", { type: "button", class: "ph-resumen", "aria-expanded": String(desplegada) },
      h("span", { class: "ph-titulo" }, T("sitio.postal.hoy_resumen", { titulo: cuantas, lugares: lugares(lista) })),
      h("span", { class: "ph-chev", "aria-hidden": "true" }, "›"));
    resumen.addEventListener("click", () => {
      desplegada = !desplegada;
      resumen.setAttribute("aria-expanded", String(desplegada));
      dentro.hidden = !desplegada;
      resumen.parentNode.classList.toggle("ph-abierta", desplegada);
    });
    return h("section", { class: `ph-card ancha ph-varias${desplegada ? " ph-abierta" : ""}` }, resumen, dentro, quita);
  };
  /** The dot of «new» only hides: nothing is rebuilt and the card keeps its height and its focus. */
  function actualizarPuntos() {
    if (!nodo) return;
    for (const postal of todas()) {
      const boton = nodo.querySelector(`[data-postal="${postal.id}"]`);
      if (boton) boton.classList.toggle("ph-vista", estaAbierta(postal));
    }
  }
  /** Puts the card in `donde` (the tab in view; null: leaves it where it is), after the celebration card `arriba` when one is open. */
  const poner = (donde, arriba = null) => {
    if (!donde) return;
    const lista = pendientes();
    if (!lista.length) {
      quitar();
      return;
    }
    const nueva = JSON.stringify(lista.map((p) => [p.id, p.titulo, p.de, p.hasta, p.sigue || "", p.dibujo]));
    if (nueva !== huella) {
      quitar();
      nodo = armar(lista);
      huella = nueva;
    }
    if (arriba && arriba.parentNode === donde) {
      if (arriba.nextSibling !== nodo) donde.insertBefore(nodo, arriba.nextSibling);
    } else if (donde.firstChild !== nodo) {
      donde.prepend(nodo);
    }
    actualizarPuntos();
    dibujar();
  };

  return { poner, actualizarPuntos };
})();
