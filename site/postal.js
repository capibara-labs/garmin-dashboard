// A postcard full screen (object `POSTAL`, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 7): the drawing of the place with the runners and a note
// by hand, then the real photos and the story. `GET /api/postales/...` (web/postales.py) sends everything already written: here it is only
// painted, always as text nodes. A town postcard is shorter: the drawing and one photo. Loaded only on opening (postal_hoy.js), after
// corredor.js, viaje_dibujos.js and escenas.js. Look and texts of the approved sample: docs/muestras/postales/flujo.html.
const POSTAL = (() => {
  const SVG = "http://www.w3.org/2000/svg";
  const PISO = 372;   // where the runners stand, in the 400 × 390 box of a scene
  const CORRE_MS = 1500, FIESTA_MS = 4200, ESCENA_MS = 6400;
  let abierta = null;   // never two at once

  const quieto = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const svgEl = (tag, attrs = {}) => {
    const node = document.createElementNS(SVG, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    return node;
  };

  const direccion = (id) => {
    const [pais, ruta, clave, lugar] = id.split("/").map(encodeURIComponent);
    return `/api/postales/${pais}/${ruta}/${clave}${lugar ? `?lugar=${lugar}` : ""}`;
  };

  // ---------- the drawing ----------

  /** The runners in the order they are drawn: in a group the person goes second, so they are not at the edge. */
  const enFila = (d) => {
    const grupo = d.corredores.length > 1;
    const lista = d.corredores.map((c) => ({
      yo: c.yo, viste: c.viste, foto: c.foto, ...(grupo ? { color: DIBUJOS.col(`g${c.color}`) } : {}),
    }));
    if (grupo) lista.splice(1, 0, lista.shift());
    return lista;
  };
  /** Where the runners stop and at what size; a scene may ask to keep a strip of its floor free (`deja`). */
  const sitio = (lista, resto, deja) => {
    const ancho = CORREDOR.caja(lista.length, resto, 1);
    let k = Math.min(1.6, 372 / (ancho.x1 - ancho.x0));
    const caja = () => CORREDOR.caja(lista.length, resto, k);
    const quiere = lista.length > 1 || resto ? 118 : 88;
    let x = Math.min(Math.max(6 - caja().x0, quiere), 394 - caja().x1);
    if (deja && x + caja().x1 > deja[0] && x + caja().x0 < deja[1]) {
      if ((ancho.x1 - ancho.x0) * 1.1 <= deja[0] - 6) {
        k = Math.min(k, (deja[0] - 6) / (ancho.x1 - ancho.x0));
        x = 6 - caja().x0;
      } else {
        k = Math.min(k, (394 - deja[1]) / (ancho.x1 - ancho.x0));
        x = deja[1] - caja().x0;
      }
    }
    return { k, x };
  };
  /** The scene of the place (without sign, stamp or confetti) with the runners in front: {svg, pinta(ms)}.
   *  A town has no scene of its own. */
  const dibujo = (d) => {
    const svg = svgEl("svg", { viewBox: "0 0 400 390", "aria-hidden": "true", focusable: "false" });
    const fondo = ESCENAS.fondo(d.escena || "llegada", "llegada")(svg, { arte: DIBUJOS.dib(d.dibujo), nombre: d.lugar });
    const lista = enFila(d);
    const equipo = CORREDOR.peloton(svg, lista, d.resto || 0);
    const { k, x } = sitio(lista, d.resto || 0, fondo.deja);
    const desde = -CORREDOR.caja(lista.length, d.resto || 0, k).x1 - 12;
    const pinta = (ms) => {
      const avance = Math.min(1, ms / CORRE_MS);
      const corre = avance < 1;
      const fiesta = !corre && ms < FIESTA_MS;
      const brinco = corre ? Math.abs(Math.sin(ms / 100)) * 4 : fiesta ? Math.abs(Math.sin(ms / 220)) * 12 : 0;
      fondo(ms);
      equipo.coloca(desde + (x - desde) * ESCENAS.util.suave(avance), PISO - brinco, k, 1);
      equipo.pose(corre ? "corre" : "festeja", ms / 100);
    };
    return { svg, pinta };
  };

  /** The postage stamp with the km of the stage. */
  const timbre = (km) => {
    const numero = String(U.dist(km, km >= 10 ? 0 : 1));
    const svg = svgEl("svg", { viewBox: "0 0 92 108", class: "postal-timbre", role: "img", "aria-label": `${numero} ${U.label()}` });
    const papel = { x: 3, y: 3, width: 86, height: 102, rx: 3, fill: "var(--postal-timbre)", stroke: "var(--postal-timbre-borde)" };
    svg.append(svgEl("rect", { ...papel, "stroke-width": 2, "stroke-dasharray": "5 3" }),
      svgEl("rect", { x: 11, y: 11, width: 70, height: 86, fill: "var(--postal-tinta)" }));
    const texto = (y, size, color, words) => {
      const node = svgEl("text", { x: 46, y, "text-anchor": "middle", "font-size": size, "font-weight": 700, fill: color });
      node.textContent = words;
      svg.append(node);
    };
    texto(56, numero.length > 3 ? 23 : 30, "var(--postal-timbre-km)", numero);
    texto(76, 15, "var(--postal-timbre)", U.label());
    return svg;
  };

  // ---------- the leaves ----------

  const firma = (nombres, mas) => {
    if (mas > 0) return T("sitio.postal.firma_mas", { nombres: nombres.join(", "), n: mas });
    if (nombres.length < 2) return nombres.join("");
    return T("sitio.postal.firma_y", { a: nombres.slice(0, -1).join(", "), b: nombres[nombres.length - 1] });
  };

  const hojaDibujo = (d, lienzo, mas) => {
    const carta = h("div", { class: "postal-carta" },
      h("p", { class: "postal-mano" }, d.mensaje, h("b", {}, firma(d.firma, d.firma_mas))),
      d.tipo === "lugar" && d.km ? timbre(d.km) : null);
    const extra = mas ? mas() : [];
    const caja = () => h("div", { class: "postal-mas-caja" }, ...extra);
    const panel = extra.length ? DS.desplegable({ titulo: T("sitio.postal.mas_sello"), liga: true, clase: "postal-mas" }, caja()) : null;
    // a postcard with nothing to open below its message (a village) sits in the middle of the card instead of leaving its lower half empty;
    // one with «Más de este sello» keeps the picture at the top so opening the panel never moves it
    return h("div", { class: panel ? "postal-hoja" : "postal-hoja postal-hoja-centrada" },
      h("div", { class: "postal-marco" }, lienzo, h("p", { class: "postal-lugar" }, d.lugar)),
      h("div", { class: "postal-txt" }, carta, panel));
  };

  const credito = (foto) => {
    const liga = /^https:\/\//.test(foto.liga || "") ? foto.liga : null;
    const autor = liga ? h("a", { href: liga, target: "_blank", rel: "noopener" }, foto.autor) : foto.autor;
    const recortada = foto.recortada ? ` · ${T("sitio.postal.recortada")}` : "";
    return h("p", { class: "postal-cred" }, `${T("sitio.postal.foto_credito")} `, autor, ` · ${foto.licencia}${recortada}`);
  };
  const hojaFoto = (foto, indice, total) => {
    const img = h("img", { alt: foto.alt, loading: "lazy", decoding: "async" });
    img.addEventListener("load", () => { if (img.naturalHeight > img.naturalWidth) img.classList.add("postal-alta"); });
    img.addEventListener("error", () => img.remove());   // the box keeps its size and the text stays
    img.setAttribute("src", foto.src);
    return h("figure", { class: "postal-hoja", "aria-label": T("sitio.postal.foto_n", { n: indice + 1, total }) },
      h("div", { class: "postal-marco" }, img),
      h("figcaption", { class: "postal-txt" }, h("h3", {}, foto.titulo), h("p", {}, foto.texto), credito(foto)));
  };
  const hojaHistoria = (d) => h("div", { class: "postal-hoja" },
    h("div", { class: "postal-txt postal-cuento", tabindex: "0" },
      h("h3", {}, T("sitio.postal.historia_t", { lugar: d.lugar })), ...d.historia.map((parrafo) => h("p", {}, parrafo))));

  // ---------- the screen ----------

  /** Opens the postcard `id`. `ops`: {volver (where the focus goes back), alCerrar(), desde, mas() -> nodes of «Más de este sello»}.
   *  False if one is already open. */
  function abrir(id, ops = {}) {
    if (abierta) return false;
    const opener = ops.volver || document.activeElement;
    const y = window.scrollY || 0;
    let cuadro = 0, pasado = 0, ultimo = null, lienzo = null, pintar = null, pista = null;
    let hojas = 0, actualizarPie = () => {}, cerrada = false;

    const fecha = h("span", {});
    const cierra = h("button", { type: "button", class: "postal-cerrar", "aria-label": T("sitio.postal.cerrar") }, "✕");
    const cuerpo = h("div", { class: "postal-cuerpo" });
    const capa = h("div", { class: "postal-capa", role: "dialog", "aria-modal": "true", "aria-label": T("sitio.postal.postal") },
      h("div", { class: "postal-barra" }, fecha, cierra), cuerpo);

    // ---- animation: it only repaints while the leaf of the drawing is on screen
    const parar = () => {
      if (cuadro) cancelAnimationFrame(cuadro);
      cuadro = 0;
      ultimo = null;
    };
    const laminaVista = () => !pista || Math.round((pista.scrollLeft || 0) / (pista.clientWidth || 1)) === 0;
    const paso = (t) => {
      cuadro = 0;
      if (cerrada) return;
      pasado = Math.min(ESCENA_MS, pasado + (ultimo === null ? 0 : Math.min(t - ultimo, 64)));
      ultimo = t;
      pintar(pasado);
      if (pasado < ESCENA_MS) cuadro = requestAnimationFrame(paso);
    };
    const seguir = () => {
      if (!pintar || cuadro) return;
      if (quieto()) {
        pasado = ESCENA_MS;
        pintar(pasado);
        return;
      }
      if (pasado < ESCENA_MS && laminaVista() && !document.hidden) cuadro = requestAnimationFrame(paso);
    };
    const repetir = () => {
      parar();
      pasado = 0;
      if (!quieto()) pintar(0);
      seguir();
    };
    const revisar = () => {
      if (!laminaVista() || document.hidden) parar();
      else seguir();
    };

    // ---- leaving
    const terminar = () => {
      if (cerrada) return;
      cerrada = true;
      parar();
      window.removeEventListener("popstate", alAtras);
      window.removeEventListener("hashchange", terminar);
      document.removeEventListener("keydown", alTeclado, true);
      document.removeEventListener("visibilitychange", revisar);
      capa.remove();
      hermanos.forEach((el) => { el.inert = false; });
      document.body.classList.remove("postal-abierta");
      abierta = null;
      window.scrollTo(0, y);
      // the screen behind may have repainted itself meanwhile: then the same button, found again
      const vuelve = opener && opener.isConnected !== false ? opener
        : document.querySelector(`[data-id="${id}"], [data-postal="${id}"]`);
      if (vuelve && vuelve.focus) vuelve.focus({ preventScroll: true });
      if (ops.alCerrar) ops.alCerrar();
    };
    const alAtras = () => {
      if (history.state && history.state.postal) return;   // back from what was on top (the summary) lands on this entry again
      const dialogo = document.querySelector("dialog[open]");   // back closes what is on top first (a video, the Compostela)
      if (!dialogo) {
        terminar();
        return;
      }
      dialogo.close();
      history.pushState({ postal: id }, "");
    };
    const cerrar = () => {   // one history entry per opening: ✕ goes back through it, like the Android back button does
      if (history.state && history.state.postal) history.back();
      else terminar();
    };
    const ir = (indice) => {
      if (!pista) return;
      const destino = Math.max(0, Math.min(hojas - 1, indice));
      pista.scrollTo({ left: destino * pista.clientWidth, behavior: quieto() ? "auto" : "smooth" });
    };
    const actual = () => Math.round((pista.scrollLeft || 0) / (pista.clientWidth || 1));
    const alTeclado = (ev) => {
      if (document.querySelector("dialog[open]")) return;   // while a sheet is open, its keys belong to it
      if (typeof RESUMEN !== "undefined" && RESUMEN.abierto()) return;   // and the summary's to the summary
      if (ev.key === "Escape") {
        ev.preventDefault();
        cerrar();
        return;
      }
      const lado = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
      if (lado && pista) {
        ev.preventDefault();
        ir(actual() + lado);
      }
      if (ev.key !== "Tab") return;   // the focus stays on the layer
      const focos = [...capa.querySelectorAll("button, a[href], summary, [tabindex='0']")]
        .filter((el) => !el.hidden && !el.closest("[hidden]"));
      if (!focos.length) return;
      const primero = focos[0], final = focos[focos.length - 1];
      if (ev.shiftKey && document.activeElement === primero) {
        ev.preventDefault();
        final.focus();
      } else if (!ev.shiftKey && document.activeElement === final) {
        ev.preventDefault();
        primero.focus();
      }
    };

    // ---- content
    const montar = (d) => {
      fecha.textContent = d.fecha;
      capa.setAttribute("aria-label", T("sitio.postal.de", { lugar: d.lugar }));
      const escena = dibujo(d);
      pintar = escena.pinta;
      lienzo = h("button", { type: "button", class: "postal-dibujo", "aria-label": T("sitio.postal.repetir") });
      lienzo.append(escena.svg);
      lienzo.addEventListener("click", repetir);
      const fotos = d.fotos.map((foto, i) => hojaFoto(foto, i, d.fotos.length));
      const historia = d.historia && d.historia.length ? hojaHistoria(d) : null;
      const lista = [hojaDibujo(d, lienzo, ops.mas), ...fotos, historia].filter(Boolean);
      hojas = lista.length;
      pista = h("div", { class: "postal-pista", tabindex: "0", role: "group", "aria-label": T("sitio.postal.hojas") }, ...lista);
      const antes = h("button", { type: "button", class: "postal-ant", "aria-label": T("sitio.postal.anterior") }, "‹");
      const despues = h("button", { type: "button", class: "postal-sig" });
      const puntos = lista.map(() => h("i", {}));
      actualizarPie = () => {
        const n = actual();
        puntos.forEach((punto, i) => punto.classList.toggle("on", i === n));
        antes.disabled = n === 0;
        const primera = d.fotos.length > 1 ? "sitio.postal.ver_fotos" : "sitio.postal.ver_foto";
        despues.textContent = T(n === hojas - 1 ? "sitio.postal.volver_dibujo"
          : n === 0 ? primera
            : historia && n === hojas - 2 ? "sitio.postal.leer_historia" : "sitio.postal.siguiente");
      };
      antes.addEventListener("click", () => ir(actual() - 1));
      despues.addEventListener("click", () => ir(actual() === hojas - 1 ? 0 : actual() + 1));
      pista.addEventListener("scroll", () => {
        actualizarPie();
        revisar();
      }, { passive: true });
      // «Ver el viaje»: the summary of this stage, over the postcard; closing it comes back to the same leaf
      const viaje = d.resumen ? h("button", { type: "button", class: "postal-viaje" }, T("sitio.postal.ver_viaje")) : null;
      if (viaje) {
        viaje.addEventListener("click", () => {
          const [pais, etapa, clave] = id.split("/");
          abrirResumen(urlResumen(clave, pais, etapa), { volver: viaje, vigente: () => !cerrada });
        });
      }
      cuerpo.replaceChildren(h("article", { class: "postal-papel" }, pista,
        h("div", { class: "postal-pie" }, antes, h("div", { class: "postal-puntos", "aria-hidden": "true" }, ...puntos), despues)),
        ...(viaje ? [viaje] : []));
      actualizarPie();
      pintar(quieto() ? ESCENA_MS : 0);
      seguir();
    };

    const aviso = (texto, reintentar) => {
      const boton = reintentar ? h("button", { type: "button", class: "postal-viaje" }, T("sitio.postal.reintentar")) : null;
      if (boton) boton.addEventListener("click", cargar);
      cuerpo.replaceChildren(...[h("p", { class: "postal-aviso", role: "status" }, texto), boton].filter(Boolean));
    };
    async function cargar() {
      aviso(T("sitio.postal.cargando"));
      try {
        const resp = await fetch(direccion(id), { credentials: "same-origin", headers: { Accept: "application/json" } });
        if (cerrada) return;
        if (resp.status === 404) {
          aviso(T("sitio.postal.no_hay"));
          return;
        }
        if (!resp.ok) throw new Error(String(resp.status));
        const d = await resp.json();
        if (cerrada) return;
        montar(d);
        if ((ui().postales || []).some((postal) => postal.id === id)) VISTOS.marcar(`p:${id}`, { valor: "abierta" });
      } catch (error) {
        if (!cerrada) aviso(T("sitio.postal.error_red"), true);
      }
    }

    const hermanos = [...document.body.children].filter((el) => !el.inert);   // only what this layer makes inert is restored
    hermanos.forEach((el) => { el.inert = true; });
    document.body.classList.add("postal-abierta");
    document.body.append(capa);
    abierta = capa;
    if (history.pushState) history.pushState({ postal: id }, "");
    window.addEventListener("popstate", alAtras);
    window.addEventListener("hashchange", terminar);
    document.addEventListener("keydown", alTeclado, true);
    document.addEventListener("visibilitychange", revisar);
    cierra.addEventListener("click", cerrar);
    cierra.focus({ preventScroll: true });
    cargar();
    return true;
  }

  return { abrir, abierta: () => !!abierta };
})();
