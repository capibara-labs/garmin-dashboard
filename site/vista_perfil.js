// The profile of a person: #persona/<id>, #persona/@usuario and #perfil (one's own). Python decides everything
// (`/api/juntos/persona/...`: relation, what is hidden, the numbers); here it is only painted. Loads after vista_feed.js (it reuses
// `feedFila`) and vista_chat.js (`chatPost`, `modReportar`, `modBloquear`), before vistas.js.

let perfilTurno = 0;
let perfilVolver = "#viaje";   // where the «←» goes: the screen the person came from (set by mostrarVista)
let perfilActual = null;       // { ref, p } of what is painted: an action repaints it in silence, without the skeleton
const perfilCache = {};        // ref -> the last answer: coming back paints it at once and refreshes in silence
const PERFIL_SELLOS_VISTOS = 6;
const PERFIL_FRASE_MAX = 80;
const PERFIL_LIGA = "https://ahilallevas.com";

const perfilIniciales = (nombre) => String(nombre || "").replace(/^@/, "").split(/\s+/).filter(Boolean).slice(0, 2)
  .map((palabra) => palabra[0].toUpperCase()).join("") || "?";
const perfilPrimerNombre = (nombre) => String(nombre || "").split(/\s+/).filter(Boolean)[0] || "";
const perfilId = (p) => p.usuario_id || p.id;
const perfilMiId = () => ($("app") && $("app").dataset.yo) || "";

/** Where «my friends» goes: the friends part of Chats. */
const perfilAmigosHref = () => "#chats/amigos";

/** What the address names: "yo" (#perfil), a number (#persona/12) or "@usuario" (#persona/@usuario); null if it is none of them. */
function perfilRef(sub) {
  if (sub === "yo" || /^\d+$/.test(sub || "")) return sub;
  return /^@[\w.]{1,30}$/.test(sub || "") ? sub : null;
}

function perfilUrl(ref) {
  if (ref === "yo") return perfilMiId() ? `/api/juntos/persona/${perfilMiId()}` : null;
  if (ref[0] === "@") return `/api/juntos/persona/@${encodeURIComponent(ref.slice(1))}`;
  return `/api/juntos/persona/${ref}`;
}

async function perfilGet(url) {
  const r = await fetchRed(url, { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!r.ok) throw await falloHttp(r);
  return r.json();
}

// ---------- the chart of the weeks (minutes or km of run per week; the selectors only change what the bars show) ----------

/** Minutes or km of run per week: every week (with zeros), the current one marked; the selector only changes which value is painted. */
function graficaPersona(semanas, periodos) {
  const caja = h("div", { class: "pers-graf" });
  const ops = periodos && periodos.length ? periodos : [4, 8, 12].map((n) => ({ n, todo: false }));
  let sel = ops.some((p) => p.n === 8 && !p.todo) ? 8 : ops[0].n;
  let todo = false;   // fixed height: choosing only changes the bars
  const selector = h("div", {});
  const pintar = () => {
    const km = unidad === "km";
    const ven = ventanaSemanas(semanas, ops, sel, todo);
    const valor = (w) => (km ? w.km : w.minutos) || 0;
    const texto = (w) => (km
      ? T("sitio.gr.p.graf_tip_km", { fecha: fechaCorta(w.inicio), km: fmt(U.dist(w.valores[0], 1), 1) })
      : T("sitio.gr.p.graf_tip", { fecha: fechaCorta(w.inicio), min: fmt(w.valores[0], 0) }));
    const etiqueta = Tn(km ? "sitio.gr.p.graf_km" : "sitio.gr.p.graf", ven.length);
    const barras = ven.map((w) => ({ inicio: w.inicio, actual: w.actual, valores: [valor(w)] }));
    caja.replaceChildren(DS.graficaBarras({ alto: 120, clases: ["s1"], etiqueta, semanas: barras, texto }));
  };
  const nombreDe = (p) => (p.todo ? T("sitio.prog.todo") : T("sitio.prog.n_sem", { n: p.n }));
  const opciones = ops.map((p) => ({ id: p.todo ? "todo" : p.n, texto: nombreDe(p) }));
  const alCambiar = (id) => {
    todo = id === "todo";
    if (!todo) sel = Number(id);
    pintarSel();
    pintar();
  };
  const pintarSel = () => selector.replaceChildren(DS.segmento({ etiqueta: T("sitio.prog.periodo"), modo: "grupo",
    activo: todo ? "todo" : sel, opciones, onCambio: alCambiar }));
  REPINTAR_UNIDAD.push({ conectado: () => caja.isConnected, pintar });
  pintarSel();
  pintar();
  return h("div", {}, selectorUnidad(), selector, caja);
}

// ---------- the pieces ----------

const perfilSoloTu = () => h("span", { class: "pf-solo" }, T("sitio.pf.solo_tu"));
const perfilOculto = (clave) => h("p", { class: "pers-oculto" }, T(clave));

/** A card with a head (title and, on the right, a small text or the «only you see this» mark). */
function perfilTarjeta(titulo, lado, ...hijos) {
  const cabecera = h("div", { class: "pf-cab" }, h("h3", { class: "card-t" }, titulo), lado || null);
  return h("section", { class: "card pf-tarjeta" }, cabecera, ...hijos.filter(Boolean));
}

/** The scene: the sky, the hills and the monito wearing what it earned in the zone of the trip (`viste`). The slot has its final height
 *  from the first frame; the drawing arrives when the monito's scripts have loaded (no new drawings: the site's own `CORREDOR`). */
function perfilEscena(p) {
  const caja = h("div", { class: "pf-escena", "aria-hidden": "true" });
  cargarViaje().then(() => {
    if (!caja.isConnected || typeof CORREDOR === "undefined") return;
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "-90 -96 180 108");
    // `meet`: the whole monito always fits in the box, whatever its width; the stage paints past the edges
    svg.setAttribute("preserveAspectRatio", "xMidYMax meet");
    CORREDOR.horizonte(svg, "");
    const mono = CORREDOR.monito(svg, { foto: p.foto || null, viste: p.viste || [] });
    mono.coloca(52, 0, 1.15, 1);
    mono.pose("quieto");
    caja.replaceChildren(svg);
  }).catch(() => {});
  return caja;
}

function perfilNumero(valor, etiqueta, href) {
  const hijos = [h("b", {}, valor), h("span", {}, etiqueta)];
  return href ? h("a", { class: "pf-num pf-num-liga", href, "aria-label": `${valor} ${etiqueta}. ${T("sitio.pf.ver_amigos")}` }, ...hijos)
    : h("div", { class: "pf-num" }, ...hijos);
}

function perfilNumeros(p) {
  const km = p.km_total === null || p.km_total === undefined ? "—" : fmt(U.dist(p.km_total), 0);
  const sellos = p.sellos ? p.sellos_n : "—";
  const amigos = p.amigos_n || 0;
  const liga = p.mia && disenoGrupos() ? perfilAmigosHref() : null;
  return h("div", { class: "pf-nums" },
    perfilNumero(km, T(U.mi() ? "sitio.pf.num_mi" : "sitio.pf.num_km")),
    perfilNumero(sellos, Tn("sitio.pf.sello", p.sellos_n)),
    perfilNumero(amigos, Tn("sitio.pf.amigo", amigos), liga));
}

// ---------- friendship: the buttons by `relacion` and what they do ----------

/** One call to /api/amigos/<id>/<verbo>, then the profile repaints with the new relation (visibility changes with it). */
async function perfilAmistad(p, verbo, boton, exito) {
  const id = perfilId(p);
  const ref = perfilActual ? perfilActual.ref : String(id);
  const res = await accion(boton, () => chatPost(`/api/amigos/${id}/${verbo}`, {}), { clave: `amistad-${id}`, exito });
  if (res.ok && perfilActual && perfilActual.ref === ref) cargarPerfil(ref, { silencioso: true });
  return res;
}

/** «Mensaje»: the server makes (or finds) the conversation of the two and answers its id; the chat is the usual one. */
async function perfilMensaje(p, boton) {
  const res = await accion(boton, () => chatPost(`/api/amigos/${perfilId(p)}/chat`, {}), { clave: `amistad-chat-${perfilId(p)}` });
  if (res.ok && res.json && res.json.chat) location.hash = `#juntos/${res.json.chat}/chat`;
}

function perfilConfirmarQuitar(p) {
  const nombre = perfilPrimerNombre(p.nombre);
  const d = grupoDialogo(T("sitio.pf.quitar_t", { nombre }), [h("p", {}, T("sitio.pf.quitar_x")),
    h("div", { class: "botones" },
      DS.boton(T("sitio.pf.quitar_si"), { onclick: (e) => {
        d.close();
        perfilAmistad(p, "quitar", e.currentTarget, T("sitio.pf.t_quitado"));
      } }),
      DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => d.close() }))]);
}

/** Report and block work for whoever the server lets one see (friends, group mates) and for whoever asked to be a friend; a limited
 *  profile of a stranger (found by name) has neither. */
const perfilPuedeModerar = (p) => !p.limitada || p.relacion === "pidio";

/** Forgets what was kept of a person (after blocking or reporting them: the next visit must ask again). */
function perfilOlvidar(id) {
  for (const ref of Object.keys(perfilCache)) {
    if (String(perfilId(perfilCache[ref])) === String(id)) delete perfilCache[ref];
  }
  if (perfilActual && String(perfilId(perfilActual.p)) === String(id)) perfilActual = null;
}

/** «⋯» and «Son amigos ✓»: remove the friend (asks first), report and block. */
function perfilMas(p) {
  const salir = () => {
    perfilOlvidar(perfilId(p));
    location.hash = perfilVolver;
  };
  const quitar = () => {
    d.close();
    perfilConfirmarQuitar(p);
  };
  const reportar = () => {
    d.close();
    modReportar("persona", perfilId(p), salir);
  };
  const bloquear = () => {
    d.close();
    modBloquear(perfilId(p), p.nombre, salir);
  };
  const opciones = [
    p.relacion === "amigo" ? DS.boton(T("sitio.pf.quitar"), { variante: "sec", onclick: quitar }) : null,
    perfilPuedeModerar(p) ? DS.boton(T("sitio.mod.reportar_persona"), { variante: "sec", onclick: reportar }) : null,
    perfilPuedeModerar(p) ? DS.boton(T("sitio.mod.bloquear_persona"), { variante: "sec", onclick: bloquear }) : null,
    DS.boton(T("sitio.ds.cancelar"), { variante: "texto", onclick: () => d.close() }),
  ].filter(Boolean);
  const d = grupoDialogo(T("sitio.pf.mas_t", { nombre: p.nombre }), [h("div", { class: "pf-opciones" }, ...opciones)]);
}

function perfilBotones(p) {
  const nombre = perfilPrimerNombre(p.nombre);
  const pide = (verbo, exito) => (e) => perfilAmistad(p, verbo, e.currentTarget, exito);
  if (p.mia) {
    return [DS.boton(T("sitio.pf.editar"), { variante: "sec", onclick: () => perfilEditar(p) }),
      p.usuario ? DS.boton(T("sitio.pf.compartir"), { variante: "sec", onclick: () => perfilCompartir(p) }) : null];
  }
  if (p.relacion === "amigo") {
    return [DS.boton(T("sitio.pf.mensaje"), { onclick: (e) => perfilMensaje(p, e.currentTarget) }),
      DS.boton(T("sitio.pf.amigos_ok"), { variante: "sec", onclick: () => perfilMas(p) })];
  }
  if (p.relacion === "pidio") {
    return [DS.boton(T("sitio.pf.aceptar"), { onclick: pide("aceptar", T("sitio.pf.t_aceptada", { nombre })) }),
      DS.boton(T("sitio.pf.ahora_no"), { variante: "sec", onclick: pide("rechazar", T("sitio.pf.t_ahora_no")) })];
  }
  if (p.relacion === "enviada") {
    return [DS.boton(T("sitio.pf.enviada"), { variante: "sec", onclick: pide("cancelar", T("sitio.pf.t_cancelada")) })];
  }
  return [DS.boton(T("sitio.pf.agregar"), { onclick: pide("pedir", T("sitio.pf.t_pedida", { nombre })) })];
}

// ---------- own profile: share and edit ----------

/** The phone's share sheet when there is one; if not (or if it fails), the link is copied. Closing the sheet is not an error. */
async function perfilCompartir(p) {
  const liga = `${PERFIL_LIGA}/@${p.usuario}`;
  if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
    try {
      await navigator.share({ title: T("sitio.pf.sh_titulo"), text: T("sitio.pf.sh_texto"), url: liga });
      return;
    } catch (e) {
      if (e && e.name === "AbortError") return;
    }
  }
  const copiada = await chatPortapapeles(liga);
  avisarAccion(T(copiada ? "sitio.pf.sh_copiada" : "sitio.pf.sh_no"), !copiada);
}

function perfilInterruptor(texto, activo) {
  const caja = h("input", { type: "checkbox", class: "pf-casilla" });
  caja.checked = !!activo;
  const fila = h("label", { class: "pf-interruptor" }, h("span", {}, texto), caja);
  return { fila, caja };
}

function perfilEditar(p) {
  const frase = h("textarea", { class: "coments-caja pf-frase", rows: "2", maxlength: String(PERFIL_FRASE_MAX), id: "pf-frase" });
  frase.value = p.frase || "";
  const actividades = perfilInterruptor(T("sitio.pf.ed_act"), (p.interruptores || {}).actividades);
  const plan = perfilInterruptor(T("sitio.pf.ed_plan"), (p.interruptores || {}).plan);
  const error = h("p", { class: "coments-error", role: "alert" });
  const guardar = DS.boton(T("sitio.pf.ed_guardar"), { onclick: async () => {
    guardar.disabled = true;
    error.textContent = "";
    const campos = { frase: frase.value.trim().slice(0, PERFIL_FRASE_MAX), compartir_actividades: actividades.caja.checked ? "1" : "0",
      compartir_plan: plan.caja.checked ? "1" : "0" };
    try {
      await chatPost("/api/perfil", campos);
      d.close();
      avisarAccion(T("sitio.pf.ed_ok"), false);
      cargarPerfil("yo", { silencioso: true });
    } catch (e) {
      error.textContent = textoError(e, "sitio.pf.ed_err");
      guardar.disabled = false;
    }
  } });
  const d = grupoDialogo(T("sitio.pf.ed_t"), [
    h("label", { class: "pf-campo", for: "pf-frase" }, T("sitio.pf.ed_frase")), frase,
    h("div", { class: "pf-interruptores" }, actividades.fila, plan.fila),
    h("p", { class: "pers-oculto" }, T("sitio.pf.ed_nota")),
    h("a", { class: "liga", href: "/perfil" }, T("sitio.pf.ed_nombre")),
    error,
    h("div", { class: "botones" }, guardar, DS.boton(T("sitio.ds.cancelar"), { variante: "sec", onclick: () => d.close() }))]);
}

// ---------- the cards ----------

/** The trips under way (the person's own and their groups'), the one that moved last first: one card, a row for each. */
function perfilViajes(p, viajes) {
  const solo = p.mia && !p.comparte.actividades ? perfilSoloTu() : null;
  const titulo = T(viajes.length > 1 ? "sitio.pf.viajes_t" : "sitio.pf.viaje_t");
  return perfilTarjeta(titulo, solo, h("div", { class: "pf-viajes" }, ...viajes.map((v) => perfilViaje(p, v))));
}

function perfilViaje(p, v) {
  const avance = v.de > 0 ? Math.max(0, Math.min(100, (v.km / v.de) * 100)) : 0;
  const pista = h("div", { class: "pf-pista", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100",
    "aria-valuenow": String(Math.round(avance)),
    "aria-label": T("sitio.pf.viaje_aria", { km: fmt(U.dist(v.km)), de: fmt(U.dist(v.de)), u: U.label() }) }, h("i", {}));
  pista.firstChild.style.width = `${avance}%`;
  const faltan = Math.max(0, v.de - v.km);
  const faltanTxt = T("sitio.pf.faltan_km", { km: fmt(U.dist(faltan)), u: U.label() });
  const quien = v.grupo ? T("sitio.pf.con_grupo", { grupo: v.grupo }) : p.mia ? T("sitio.pf.por_tu_cuenta") : "";
  const linea = [quien, faltanTxt].filter(Boolean).join(" · ");
  return h("div", { class: "pf-un-viaje" },
    h("p", { class: "pf-zona" }, v.zona),
    h("div", { class: "pf-viaje" }, h("b", {}, T("sitio.pf.rumbo", { lugar: v.rumbo })),
      h("span", {}, T("sitio.pf.viaje_km", { km: fmt(U.dist(v.km)), de: fmt(U.dist(v.de)), u: U.label() }))),
    pista, h("p", { class: "pers-faltan" }, linea));
}

/** The stamps: the same drawing as the passport (`VIAJE.sello`), in slots of a fixed shape that fill when the drawing's scripts arrive. */
function perfilPasaporte(p) {
  const todos = p.sellos || [];
  let abierto = false;
  const rejilla = h("div", { class: "pf-sellos" });
  const pie = h("div", { class: "pf-pie" });
  const sellar = (q, ranura) => {
    if (typeof VIAJE === "undefined") return;
    ranura.innerHTML = VIAJE.sello(q, VIAJE.giro(q.id));
  };
  const ranuraDe = (q) => {
    const etiqueta = q.grupo ? T("sitio.pf.sello_grupo", { nombre: q.nombre }) : q.nombre;
    const ranura = p.mia ? h("a", { class: "pf-sello", href: "#viaje/mio/pasaporte", "aria-label": etiqueta })
      : h("span", { class: "pf-sello", role: "img", "aria-label": etiqueta });
    ranura.append(DS.esqueleto({ forma: "bloque" }));
    return ranura;
  };
  const pintar = () => {
    const vistos = abierto ? todos : todos.slice(0, PERFIL_SELLOS_VISTOS);
    const ranuras = vistos.map((q) => [q, ranuraDe(q)]);
    rejilla.replaceChildren(...ranuras.map(([, ranura]) => ranura));
    cargarViaje().then(() => ranuras.forEach(([q, ranura]) => {
      if (!ranura.isConnected) return;
      ranura.replaceChildren();
      sellar(q, ranura);
    })).catch(() => {});
    const hay = (p.sellos_n || todos.length) > PERFIL_SELLOS_VISTOS;
    if (!hay) {
      pie.replaceChildren();
      return;
    }
    pie.replaceChildren(p.mia ? h("a", { class: "liga", href: "#viaje/mio/pasaporte" }, T("sitio.pf.ver_todos"))
      : DS.boton(T(abierto ? "sitio.pf.ver_menos" : "sitio.pf.ver_todos"), { variante: "texto", chico: true,
        "aria-expanded": String(abierto), onclick: () => { abierto = !abierto; pintar(); } }));
  };
  pintar();
  const cuenta = Tn("sitio.pf.pas_cuenta", p.sellos_n);
  const lado = p.mia && !p.comparte.actividades ? perfilSoloTu() : h("span", { class: "pf-lado" }, cuenta);
  return perfilTarjeta(T("sitio.pf.pas_t"), lado,
    todos.length ? rejilla : h("p", { class: "pers-oculto" }, T(p.mia ? "sitio.pf.pas_vacio_mio" : "sitio.pf.pas_vacio")), pie);
}

function perfilSemana(p) {
  const s = p.semana;
  const pr = p.progreso;
  const solo = p.mia && !p.comparte.plan ? perfilSoloTu() : null;
  let cifra = perfilOculto("sitio.gr.p.sin_datos");
  if (s) {
    const texto = s.objetivo ? T("sitio.gr.p.min_de", { hechos: fmt(s.minutos, 0), meta: fmt(s.objetivo, 0) })
      : T("sitio.gr.p.min_solo", { hechos: fmt(s.minutos, 0) });
    cifra = h("p", { class: "pers-dato" }, texto);
  }
  let faltan = null;
  if ((p.comparte.plan || p.mia) && s && s.objetivo) {
    const texto = s.faltan.length ? T("sitio.gr.p.faltan", { lista: personaFaltan(s.faltan) }) : T("sitio.gr.p.al_dia");
    faltan = h("p", { class: "pers-faltan" }, texto);
  }
  const sinPlan = !p.comparte.plan && !p.mia ? perfilOculto("sitio.gr.p.no_plan") : null;
  const grafica = pr && pr.semanas.length ? graficaPersona(pr.semanas, pr.periodos) : null;
  return perfilTarjeta(T("sitio.gr.p.semana_t"), solo, cifra, faltan, sinPlan, grafica);
}

/** The rows of «Logros» that the person shares (Python sends `null` for what is off); with none, no card. */
function perfilLogros(p) {
  const hechos = p.hechos || {};
  const marca = (apagado) => (p.mia && apagado ? perfilSoloTu() : null);
  const fila = (etiqueta, valor, apagado) => h("p", {},
    h("span", { class: "soft" }, etiqueta), h("span", { class: "pf-dato" }, valor, marca(apagado)));
  const filas = [];
  if (hechos.racha !== null && hechos.racha !== undefined) {
    const racha = hechos.racha > 0 ? Tn("sitio.pf.racha", hechos.racha) : T("sitio.gr.p.sin_racha");
    filas.push(fila(T("sitio.pf.l_racha"), racha, !p.comparte.plan));
  }
  if (hechos.mas_larga_km) {
    const clave = hechos.mas_larga_tipo === "caminata" ? "sitio.pf.l_larga_caminata" : "sitio.pf.l_larga_corrida";
    filas.push(fila(T(clave), Tm("sitio.km_n", { n: fmt(U.dist(hechos.mas_larga_km, 1), 1) }), !p.comparte.actividades));
  }
  if (hechos.carreras) filas.push(fila(T("sitio.pf.l_carreras"), Tn("sitio.pf.carreras", hechos.carreras), !p.comparte.actividades));
  if (hechos.proxima) {
    const c = hechos.proxima;
    const km = c.distancia_km ? fmt(U.dist(c.distancia_km, 1), 1) : null;
    const fecha = fechaCorta(c.fecha);
    const valor = km ? T("sitio.pf.proxima", { km, u: U.label(), fecha }) : T("sitio.pf.proxima_sola", { fecha });
    filas.push(fila(T("sitio.pf.l_proxima"), valor, !p.comparte.plan));
  }
  return filas.length ? perfilTarjeta(T("sitio.pf.logros_t"), null, h("div", { class: "pf-hechos" }, ...filas)) : null;
}

/** The activities: the rows of the feed (reactions and comments), «Corridas | Todas» when there are other kinds, and «Ver más». */
function perfilActividades(p) {
  const lista = h("div", { class: "pers-acts" });
  const aviso = h("div", { "aria-live": "polite" });
  const mas = h("div", { class: "feed-mas" });
  let siguiente = p.actividades.siguiente;
  let solo = p.actividades.solo === "todas" ? "" : "run";
  if (!feedCache.emojis.length) feedCache.emojis = p.emojis || [];
  const id = perfilId(p);
  const url = (antes) => {
    const filtro = solo ? `&solo=${solo}` : "";
    const pagina = antes ? `&antes=${encodeURIComponent(antes)}` : "";
    return `/api/juntos/feed?persona=${id}${filtro}${pagina}`;
  };
  const vacio = () => h("p", { class: "pers-oculto" }, T(solo ? "sitio.gr.p.sin_corr" : "sitio.gr.p.sin_act"));
  const filas = (items) => items.map((it) => feedFila(it, aviso, false));
  const pintarLista = (items) => lista.replaceChildren(aviso, ...filas(items), ...(items.length ? [] : [vacio()]));
  const verMas = async (e) => {
    e.currentTarget.disabled = true;
    try {
      const r = await grupoGet(url(siguiente));
      lista.append(...filas(r.items));
      siguiente = r.siguiente;
    } catch (err) { /* the button comes back below */ }
    pintarMas();
  };
  const botonMas = () => DS.boton(T("sitio.gr.feed_mas"), { variante: "sec", chico: true, onclick: verMas });
  const pintarMas = () => mas.replaceChildren(...(siguiente ? [botonMas()] : []));
  pintarLista(p.actividades.items);
  pintarMas();
  const tipos = [{ id: "run", texto: T("sitio.gr.p.solo_corr") }, { id: "todas", texto: T("sitio.gr.p.todas") }];
  const selector = p.actividades.hay_otras ? DS.segmento({ etiqueta: T("sitio.pf.act_t"), modo: "grupo", clase: "pers-selector",
    activo: solo ? "run" : "todas", opciones: tipos,
    onCambio: async (opcion) => {
      solo = opcion === "run" ? "run" : "";
      try {
        const r = await grupoGet(url());
        siguiente = r.siguiente;
        pintarLista(r.items);
        pintarMas();
      } catch (err) { aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: T("sitio.gr.feed_err") })); }
    } }) : null;
  const marca = p.mia && !p.comparte.actividades ? perfilSoloTu() : null;
  const cabecera = h("div", { class: "pf-cab" }, h("h3", { class: "card-t" }, T("sitio.pf.act_t")), marca);
  const todas = p.mia && ui().actividades_url
    ? h("div", { class: "pf-pie" }, DS.boton(T("sitio.ma.ver_mias"), { variante: "sec", chico: true, href: "#actividades" })) : null;
  return h("section", { class: "juntos-feed pf-acts", "aria-label": T("sitio.pf.act_t") }, cabecera, selector, lista, mas, todas);
}

function perfilLimitada(p) {
  const nombre = perfilPrimerNombre(p.nombre);
  const texto = p.relacion === "pidio" ? T("sitio.pf.lim_pidio", { nombre }) : T("sitio.pf.lim_x", { nombre });
  return h("section", { class: "card pf-candado" },
    h("h3", { class: "card-t" }, T("sitio.pf.lim_t")), h("p", { class: "pers-oculto" }, texto));
}

// ---------- the screen ----------

/** The top row: one's own profile (as a tab) has its title and the gear; somebody's has the «←» and their @user and the «⋯». */
function perfilBarra(p, ref) {
  if (p.mia && ref === "yo") {
    const ajustes = h("a", { class: "boton-ico", href: "/ajustes", "aria-label": T("sitio.pf.ajustes") }, DS.ico("engrane"));
    return h("header", { class: "pf-bar" }, h("h1", { class: "pf-titulo" }, T("sitio.pf.titulo_mio")), ajustes);
  }
  const atras = DS.boton("←", { variante: "texto", chico: true, href: perfilVolver, "aria-label": T("sitio.pf.atras") });
  const titulo = h("h1", { class: "pf-titulo" }, p.usuario ? `@${p.usuario}` : p.nombre);
  const conOpciones = !p.mia && (p.relacion === "amigo" || perfilPuedeModerar(p));
  const mas = conOpciones ? DS.boton("⋯", { variante: "texto", chico: true, "aria-label": T("sitio.pf.mas"),
    onclick: () => perfilMas(p) }) : null;
  return h("header", { class: "pf-bar pf-bar-atras" }, atras, titulo, mas);
}

function perfilPintar(p, ref) {
  const nombre = p.nombre;
  const comunes = (p.grupos || []).map((g) => g.nombre);
  const sharing = !p.mia && p.relacion !== "amigo" && comunes.length;
  const via = sharing ? h("p", { class: "pf-via" }, T("sitio.pf.via", { grupos: personaLista(comunes) })) : null;
  const identidad = h("div", { class: "pf-id" },
    h("div", { class: "pf-foto" },
      DS.avatar({ iniciales: perfilIniciales(nombre), color: perfilId(p), foto: p.foto || null, grande: true })),
    h("div", { class: "pf-quien" }, h("h2", { class: "pf-nombre" }, nombre),
      p.usuario ? h("p", { class: "pf-usuario" }, `@${p.usuario}`) : null,
      p.frase ? h("p", { class: "pf-frase-txt" }, p.frase) : null),
    via,
    h("div", { class: "pf-acciones" }, ...perfilBotones(p).filter(Boolean)),
    p.limitada ? null : perfilNumeros(p));
  const partes = [perfilBarra(p, ref), perfilEscena(p), identidad];
  if (p.limitada) partes.push(perfilLimitada(p));
  else if (p.pausa && !p.mia) partes.push(perfilTarjeta(T("sitio.gr.p.semana_t"), null, perfilOculto("sitio.gr.p.pausa")));
  else {
    if (p.pausa) partes.push(perfilOculto("sitio.gr.p.pausa_mia"));   // one's own comes whole; the note says what the groups see
    const viajes = p.viajes || (p.viaje ? [p.viaje] : []);
    const tarjetas = [viajes.length ? perfilViajes(p, viajes) : null, p.sellos ? perfilPasaporte(p) : null,
      perfilSemana(p), perfilLogros(p)];
    partes.push(h("div", { class: "pf-cuerpo" }, ...tarjetas.filter(Boolean),
      p.actividades ? perfilActividades(p) : perfilTarjeta(T("sitio.pf.act_t"), null, perfilOculto("sitio.gr.p.no_act"))));
  }
  $("vista-persona").replaceChildren(h("div", { class: "pf" }, ...partes));
}

/** The skeleton: the same slots as the real screen (scene, face, lines, buttons, numbers, cards), so nothing moves when it arrives. */
function perfilEsqueleto() {
  const tarjeta = (alto) => h("div", { class: "card pf-tarjeta" },
    DS.esqueleto({ forma: "linea", ancho: "40%" }), DS.esqueleto({ forma: "bloque", alto }));
  return h("div", { class: "pf", role: "status", "aria-busy": "true" },
    h("span", { class: "solo-lector" }, T("sitio.pf.cargando")),
    h("div", { class: "pf-bar" }, DS.esqueleto({ forma: "linea", ancho: "40%" })),
    h("div", { class: "pf-escena" }),
    h("div", { class: "pf-id" },
      h("div", { class: "pf-foto" }, DS.esqueleto({ forma: "circulo", ancho: "5.5em", alto: "5.5em" })),
      h("div", { class: "pf-quien" }, DS.esqueleto({ forma: "linea", ancho: "55%" }), DS.esqueleto({ forma: "linea", ancho: "35%" })),
      h("div", { class: "pf-acciones" }, DS.esqueleto({ forma: "bloque", alto: "44px" })),
      h("div", { class: "pf-nums" }, DS.esqueleto({ forma: "bloque", alto: "3.8em" }))),
    h("div", { class: "pf-cuerpo" }, tarjeta("4em"), tarjeta("6em"), tarjeta("8em")));
}

/** The answer 404 («does not exist» and «not allowed» are the same) and the other failures (with «Reintentar»). */
function perfilFallo(e, ref) {
  if (e && e.status === 404) {
    return DS.estadoVacio({ icono: "personas", titulo: T("sitio.gr.p.no_enc_t"), texto: T("sitio.gr.p.no_enc"),
      accion: { texto: T("sitio.pf.atras"), href: perfilVolver } });
  }
  return DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: textoError(e, "sitio.gr.err"), detalle: e && e.message ? e.message : String(e),
    onReintentar: () => cargarPerfil(ref) });
}

async function cargarPerfil(ref, { silencioso = false } = {}) {
  const turno = ++perfilTurno;
  const raiz = $("vista-persona");
  const url = ref ? perfilUrl(ref) : null;
  if (!url) {
    raiz.replaceChildren(perfilFallo({ status: 404 }, ref));
    return;
  }
  const guardada = perfilCache[ref];
  if (guardada && !silencioso) {
    perfilActual = { ref, p: guardada };
    perfilPintar(guardada, ref);
  } else if (!silencioso) {
    perfilActual = null;
    raiz.replaceChildren(perfilEsqueleto());
  }
  try {
    const p = await perfilGet(url);
    if (turno !== perfilTurno) return;
    perfilCache[ref] = p;
    perfilActual = { ref, p };
    DS.conFundido(raiz, () => perfilPintar(p, ref));
  } catch (e) {
    if (turno !== perfilTurno) return;
    const noEsta = !!e && e.status === 404;   // blocked, removed or no longer visible: what was kept must go, painted or not
    if (noEsta) {
      delete perfilCache[ref];
      perfilActual = null;
    } else if (guardada || silencioso) {
      return;   // with something painted, a failed refresh does not tear it down
    }
    raiz.replaceChildren(perfilFallo(e, ref));
  }
}
