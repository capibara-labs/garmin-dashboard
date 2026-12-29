// The redesigned group screens (test switch «Diseño nuevo de grupos»): the Chats tab and its list, the group screen map-first, the full
// screen map, the sheets (who put what, «⋯») and Tu viaje with the same layout. Python decides everything (`ui.diseno_grupos`,
// `ui.sencillo[].meta`, `aporte` of the trip answer); here it is only painted. Off, none of this runs. Loads after vista_viajes.js.

/** Is the redesign on for this person? Python puts `ui.diseno_grupos` only when the switch is on. */
const disenoGrupos = () => !!(datos && datos.ui && datos.ui.diseno_grupos);

// ---------- the numbers and the list of chats (from what /api/grupos already brings: no new request, no new loop) ----------

/** The ids of the person's groups, newest message first: Python's order, refined with the messages the cache already holds. */
function disenoChatIds() {
  const base = ((datos.ui.diseno_grupos || {}).chats || []).map(String);
  const ultimo = (id) => {
    const x = (grupoCache.lista || []).find((y) => String(y.id) === id);
    const mensajes = (x && x.chat && x.chat.ultimos) || [];
    return mensajes.length ? mensajes[mensajes.length - 1].id : 0;
  };
  return [...base].sort((a, b) => ultimo(b) - ultimo(a) || base.indexOf(a) - base.indexOf(b));
}

/** The group invitations waiting for an answer: Python's number (`ui.diseno_grupos.invitaciones`), kept up to date by the box of Viajes. */
let invitacionesN = null;
const disenoInvitaciones = () => (invitacionesN !== null ? invitacionesN : ((datos.ui.diseno_grupos || {}).invitaciones || 0));
/** The box of invitations on Viajes tells how many are left (after loading or answering); the tab number follows. */
function invitacionesPendientes(n) {
  invitacionesN = n;
  if (disenoGrupos()) disenoRefrescar();
}

/** The unread number of the Chats tab: the groups' messages, the direct messages, the friend requests and the group invitations waiting. */
const disenoSinLeer = () => (grupoCache.lista || []).reduce((suma, x) => suma + (x.sin_leer > 0 ? x.sin_leer : 0), 0)
  + amigosSinLeer() + amigosPedidosN() + disenoInvitaciones();

/** Where the Chats tab goes: the chat itself only with one group and nobody to talk to (no friends, no requests); the list otherwise
 *  (also with none: create or join). */
function disenoChatsHref() {
  const ids = disenoChatIds();
  return ids.length === 1 && !amigosHay() ? `#juntos/${ids[0]}/chat` : "#chats";
}

/** Where a typed or old «#chats» goes: the chat itself with exactly one group and nobody to talk to; the list otherwise. A part of the
 *  list (#chats/actividad, #chats/amigos: a push, a link, the profile) always opens where it says. */
function disenoRutaChats(parte) {
  if (parte === "actividad" || parte === "amigos") return `chats/${parte}`;
  const ids = disenoChatIds();
  return ids.length === 1 && !amigosHay() ? `juntos/${ids[0]}/chat` : "chats";
}

/** The bottom bar of the redesign: Viajes, Chats (with the unread number), Entreno when the person has it, and Perfil. The play button of
 *  the apps always sits after the second tab: with Entreno (four tabs) that is the middle of five places, without it (three tabs) the
 *  third place of four stays empty (`.en-quinta` / `.en-cuarta` in componentes.css). */
function disenoTabs() {
  const n = disenoSinLeer();
  const items = [{ id: "viajes", texto: T("sitio.tab.viajes"), icono: "globo", href: "#viaje", punto: false },
    { id: "chats", texto: T("sitio.tab.chats"), icono: "chat", href: disenoChatsHref(), cuenta: n,
      etiquetaCuenta: T("sitio.dg.tab_chats_n", { n }) },
    ...(hayEntreno() ? [{ id: "entreno", texto: T("sitio.tab.entreno"), icono: "hoy", href: ultimoEntreno }] : []),
    { id: "perfil", texto: T("sitio.tab.perfil"), icono: "persona", href: "#perfil" }];
  const nav = DS.tabs({ items, actual: null });
  nav.classList.add("tabs-chats");
  return nav;
}

/** Keeps the number of the tab up to date (and the list of chats, if it is on screen); called whenever the groups list changes. */
function disenoRefrescar() {
  const nodo = document.querySelector("#tabs .tab-cuenta");
  const n = disenoSinLeer();
  if (nodo) DS.tabs.cuenta(nodo, n, T("sitio.dg.tab_chats_n", { n }));
  const tab = document.querySelector('#tabs [data-tab="chats"]');
  if (tab) tab.setAttribute("href", disenoChatsHref());
  if (chatsRaiz() && !chatsRaiz().hidden) {
    disenoChatsCuenta();
    if (chatsRaiz().dataset.parte === "mensajes") disenoChatsLlenar();
  }
}

/** Which tab is lit: the chat itself and the list are Chats; one's own profile is Perfil and somebody else's (one gets there from a chat,
 *  a feed or a group) stays on Chats; the group screens and Tu viaje are Viajes. */
function disenoTabDe(vista, sub2, sub) {
  if (vista === "chats" || (vista === "grupo" && sub2 === "chat")) return "chats";
  if (vista === "persona") return sub === "yo" || sub === perfilMiId() ? "perfil" : "chats";
  return tabDe(vista);
}

/** Where the «←» of a chat goes (decided once when it opens): the group screen it came from, the list of chats, or Viajes with one
 *  group. */
function disenoChatVolver(previa, id) {
  if (amigosChatDe(id)) return /^#persona\//.test(previa) ? previa : "#chats";   // a direct chat comes from the list or a profile
  if (previa === `#viaje/g/${id}` || previa === `#juntos/${id}`) return `#viaje/g/${id}`;
  return disenoChatIds().length > 1 || amigosHay() ? "#chats" : "#viaje";
}

// ---------- #chats: the list of groups ----------

const chatsRaiz = () => $("vista-chats");

/** The faces of group `id` everywhere its chat is named: the three most active this week, chosen and ordered by Python (`grupos.caras_de`,
 *  the same as on the cards of the groups). [] until the list of groups arrives. */
const disenoCaras = (id) => {
  const grupo = (grupoCache.lista || []).find((y) => y.id === Number(id)) || {};
  return ((grupo.caras || {}).caras || []).slice(0, 3);
};
/** Fills the faces of the header of the open chat (called whenever the list of groups arrives). */
function disenoCarasLlenar() {
  document.querySelectorAll(".dg-atras-caras[data-grupo]").forEach((nodo) => {
    nodo.replaceChildren(...DS.carasGrupo({ caras: disenoCaras(nodo.dataset.grupo) }));
  });
}

/** What a chat row says for group `id`: its name and faces (the cache of groups, `sencilloNombre`), the last message and the unread
 *  number. */
function disenoDatosFila(id) {
  const gid = Number(id);
  const x = (grupoCache.lista || []).find((y) => y.id === gid) || {};
  const mensajes = chicoMensajes((x.chat && x.chat.ultimos) || [], previosChico[gid]);
  const nombre = sencilloNombre(gid) || T("sitio.selector.grupo");
  const resumen = x.chat ? sencilloResumenChico(mensajes) || T("sitio.dg.sin_mensajes") : T("sitio.gr.cargando");
  const n = x.sin_leer > 0 ? x.sin_leer : 0;
  return { nombre, caras: disenoCaras(gid), mas: 0, resumen, n,
    etiqueta: [T("sitio.dg.chat_de", { grupo: nombre }), resumen, n > 0 ? T("sitio.chat.sin_leer", { n }) : ""]
      .filter(Boolean).join(". ") };
}

/** The row of group `id` in `filas` (made once, then only refilled). */
function disenoFilaDe(id, filas) {
  const x = disenoDatosFila(id);
  const textoMas = (m) => T("sitio.selector.mas", { n: m });
  if (!filas[id]) filas[id] = DS.filaChat({ href: `#juntos/${id}/chat`, grupo: id, textoMas, ...x });
  filas[id].poner(x);
  DS.globito.poner(filas[id].querySelector(".globito"), x.n, T("sitio.chat.sin_leer", { n: x.n }));
  return filas[id];
}

const chatsFilas = {};   // {groupId: row}: kept between paints, so the list never rebuilds while it changes

/** Fills the list of Mensajes: the groups and the direct conversations together, newest message first. */
function disenoChatsLlenar() {
  const raiz = chatsRaiz();
  const lista = raiz && raiz.querySelector(".fc-lista");
  if (!lista) return;
  lista.replaceChildren(...amigosFilasMezcladas(chatsFilas, disenoFilaDe));
}

const CHATS_PARTES = { mensajes: "#chats", actividad: "#chats/actividad", amigos: "#chats/amigos" };

/** The number of requests on «Amigos» (reserved room: with none the badge is empty and invisible, so the segment never changes width). */
function disenoChatsCuenta() {
  const nodo = document.querySelector("#vista-chats .ch-seg-n");
  if (!nodo) return;
  const n = amigosPedidosN();
  nodo.textContent = n > 9 ? "9+" : n > 0 ? String(n) : "";
  nodo.dataset.n = String(n);
  const boton = nodo.parentNode;
  boton.setAttribute("aria-label", n > 0 ? `${T("sitio.ch.amigos")}. ${Tn("sitio.ch.pedidos_n", n)}` : T("sitio.ch.amigos"));
}

/** «Mensajes | Actividad | Amigos»: three places of one screen, each its own address (a tap changes the hash). */
function disenoChatsSegmento(parte) {
  const opciones = Object.keys(CHATS_PARTES).map((id) => ({ id, texto: T(`sitio.ch.${id}`) }));
  const segmento = DS.segmento({ etiqueta: T("sitio.ch.que_ver"), modo: "grupo", clase: "ch-seg", activo: parte, opciones,
    onCambio: (id) => { location.hash = CHATS_PARTES[id]; } });
  segmento.querySelector('[data-id="amigos"]').append(h("em", { class: "ch-seg-n", "aria-hidden": "true" }));
  return segmento;
}

/** Mensajes: with nothing at all, the way in (create or join); otherwise the list. The groups list and the direct list are asked again
 *  once, quietly: they carry the unread numbers and the last messages. */
function disenoChatsMensajes(cuerpo) {
  const sinNada = !disenoChatIds().length && !amigosHay();
  if (sinNada) {
    cuerpo.replaceChildren(tarjetaSinGrupo());
    return;
  }
  cuerpo.replaceChildren(h("nav", { class: "fc-lista ancha", "aria-label": T("sitio.ch.lista_aria") }),
    h("p", { class: "ch-nota" }, T("sitio.ch.nota_directos")));
  disenoChatsLlenar();
  if (nGrupos() > 0) {
    grupoGet("/api/grupos").then((lista) => {
      grupoCache.lista = lista;
      lista.forEach((x) => { if (grupoLeidos.delete(String(x.id))) x.sin_leer = 0; });
      chatPonerGlobitos();
      if (!chatsRaiz().hidden) disenoChatsLlenar();
    }).catch(() => {});
  }
  if (amigosHay()) amigosChatsPedir(AMIGOS_FRESCO_MS).then(() => { if (!chatsRaiz().hidden && cuerpo.isConnected) disenoChatsLlenar(); });
}

/** #chats, #chats/actividad and #chats/amigos. The same part painted again (a data refresh) is only refilled: what was typed stays. */
function renderChats(sub) {
  const raiz = chatsRaiz();
  if (!raiz) return;
  quitarSelector();
  const parte = sub === "actividad" || sub === "amigos" ? sub : "mensajes";
  const sinLista = parte === "mensajes" && !raiz.querySelector(".fc-lista") && (disenoChatIds().length || amigosHay());
  if (raiz.dataset.parte === parte && raiz.querySelector(".ch-cuerpo") && !sinLista) {
    disenoChatsCuenta();
    if (parte === "mensajes") disenoChatsLlenar();
    return;
  }
  raiz.dataset.parte = parte;
  const titulo = h("h2", { class: "titular ancha dg-titulo" }, T("sitio.dg.chats_t"));
  const cuerpo = h("div", { class: "ch-cuerpo ancha" });
  raiz.replaceChildren(titulo, disenoChatsSegmento(parte), cuerpo);
  disenoChatsCuenta();
  if (parte === "actividad") amigosActividad(cuerpo);
  else if (parte === "amigos") amigosParte(cuerpo);
  else disenoChatsMensajes(cuerpo);
}

// ---------- the back row of a chat: «← Chats» and the «Mapa» button of that group ----------

/** The one compact row above a full chat (design on): «←», the group's name (cut with «…»), the mute bell and the «Mapa» pill.
 *  `destino` = chatVolver. The group's own header and the mute link are hidden there (the bell takes the link's place). */
function disenoAtrasChat(M, destino) {
  if (M.directo !== undefined) {
    amigosAtrasDirecto(M, destino);
    return;
  }
  const nombre = grupoNombreConocido(M.id);
  const nombreAria = nombre || T("sitio.tab.grupo");
  const aLaLista = destino === "#chats";
  const aGrupo = destino === `#viaje/g/${M.id}`;
  const aria = aLaLista ? T("sitio.dg.volver_chats") : aGrupo ? nombreAria : T("sitio.viajes.volver");
  const atras = DS.boton("←", { variante: "texto", chico: true, class: "boton texto chico dg-flecha", "aria-label": aria,
    onclick: () => { location.hash = destino; } });
  const mapa = DS.boton(T("sitio.dg.mapa"), { variante: "sec", chico: true, class: "boton sec chico", href: `#viaje/g/${M.id}`,
    "aria-label": T("sitio.dg.mapa_aria", { grupo: nombreAria }) });
  const caras = h("span", { class: "fc-caras dg-atras-caras", "aria-hidden": "true", "data-grupo": String(M.id) });
  const titulo = h("b", { class: "dg-atras-n" }, nombre);   // empty (not «Grupos») until the name is known: no flash of a wrong word
  const hijos = [atras, caras, titulo];
  if (M.S) hijos.push(disenoCampana(M));
  M.atras.replaceChildren(...hijos, mapa);
  M.atrasNombre = { titulo, mapa, atras, aGrupo, nombre };
  M.atras.classList.add("dg-atras");
  disenoCarasLlenar();
  M.cab.hidden = true;
}

/** A chat opened by a direct link can build its row before the list of groups arrives: when the name shows up, the title and the
 *  labels of the «←» and «Mapa» buttons are corrected in place (same nodes, so nothing jumps). */
function disenoAtrasNombreCorregir(M) {
  const fila = M.atrasNombre;
  if (!fila || M.directo !== undefined) return;
  const nombre = grupoNombreConocido(M.id);
  if (!nombre || nombre === fila.nombre) return;
  fila.nombre = nombre;
  fila.titulo.textContent = nombre;
  fila.mapa.setAttribute("aria-label", T("sitio.dg.mapa_aria", { grupo: nombre }));
  if (fila.aGrupo) fila.atras.setAttribute("aria-label", nombre);
  if (M.titulo) M.titulo.textContent = nombre;
}

/** The mute bell: a small button that presses the chat's own (hidden) mute button and follows its state. That button may not exist yet
 *  when the row is built (the chat makes it a moment later): `M.alSilencio` hands it over then. */
function disenoCampana(M) {
  const campana = DS.boton("", { variante: "sec", chico: true, class: "boton sec chico dg-campana", ico: "campana",
    "aria-label": T("sitio.chat.silenciar"), "aria-pressed": "false" });
  let original = null;
  const seguir = () => {
    campana.setAttribute("aria-label", original.textContent);
    campana.setAttribute("aria-pressed", original.getAttribute("aria-pressed") || "false");
  };
  M.alSilencio = (boton) => {
    original = boton;
    campana.onclick = () => original.click();
    seguir();
    if (typeof MutationObserver === "function") {
      new MutationObserver(seguir).observe(original, { attributes: true, childList: true, characterData: true });
    }
  };
  if (M.S && M.S.silenciar) M.alSilencio(M.S.silenciar);
  return campana;
}

// ---------- the sheets ----------

/** «⋯» of a group: everything the old group screen had, in one list (each row is a link to where it already lives). */
function disenoHojaMas(id, nombre, admin) {
  const filas = [["sitio.dg.mas_integrantes", `#juntos/${id}`], ["sitio.dg.mas_invitar", `/grupos/${id}`],
    ["sitio.dg.mas_ruta", `#juntos/${id}/viaje`], ["sitio.dg.mas_amigos", "#chats/amigos"],
    ["sitio.dg.mas_pausa", `/grupos/${id}`], ...(admin ? [["sitio.dg.mas_ajustes", `/grupos/${id}`]] : [])];
  const alTocar = (clave) => (e) => {
    d.close();
    if (clave !== "sitio.dg.mas_integrantes") return;
    e.preventDefault();   // «Integrantes» opens the list of people (the group page it used to point to is Viajes now)
    disenoHojaIntegrantes(id, nombre);
  };
  const d = grupoDialogo(nombre, [h("ul", { class: "dg-hoja-lista" }, ...filas.map(([clave, href]) =>
    h("li", {}, h("a", { class: "dg-hoja-fila", href, onclick: alTocar(clave) }, T(clave)))))]);
  return d;
}

/** The people of a group in a sheet (the same list Python already sends to the group screen), each a link to their profile. */
function disenoHojaIntegrantes(id, nombre) {
  const lista = h("ul", { class: "dg-hoja-lista", "aria-live": "polite" }, h("li", {}, T("sitio.dg.integrantes_carga")));
  const d = grupoDialogo(T("sitio.dg.mas_integrantes"), [lista]);
  grupoGet(`/api/grupos/${id}`).then((g) => {
    const fila = (m) => {
      const nombrePersona = m.usuario_id === g.yo ? T("sitio.viaje.g_tu") : m.nombre;
      const cara = DS.avatar({ iniciales: m.nombre.replace(/^@/, "").slice(0, 1).toUpperCase(), color: m.usuario_id, foto: m.foto });
      const liga = h("a", { class: "dg-hoja-fila", href: `#persona/${m.usuario_id}`, onclick: () => d.close() }, cara, ` ${nombrePersona}`);
      return h("li", {}, liga);
    };
    lista.replaceChildren(...(g.miembros || []).map(fila));
  }).catch(() => { lista.replaceChildren(h("li", {}, T("sitio.dg.integrantes_error"))); });
  return d;
}

/** The person lines of a «who put what» row: «Tú», name, km of the total. Same facts as the old ranking, same privacy (Python filtered). */
function disenoHojaAporte(a, orden) {
  const kmDe = (km) => fmt(U.dist(km, 1), U.dist(km, 1) % 1 ? 1 : 0);
  const filas = [...a.personas].sort((x, y) => (x.puesto || 0) - (y.puesto || 0)).map((p) => ({
    nombre: p.yo ? T("sitio.viaje.g_tu") : p.nombre, km: p.km, color: p.color, foto: p.foto }));
  if (a.otros && a.otros.km > 0) filas.push({ nombre: T("sitio.viaje.g_otros"), km: a.otros.km, color: 0 });
  const inicial = (f) => f.nombre.replace(/^@/, "").slice(0, 1).toUpperCase();
  const cara = (f) => (f.color ? DS.avatar({ iniciales: inicial(f), color: f.color, foto: f.foto }) : h("span", {}));
  const muestra = (f) => h("span", { class: "dg-muestra", style: "background:var(--" + "viaje-g" + f.color + ")" });
  const cuanto = (f) => T("sitio.viaje.g_km_de", { km: kmDe(f.km), total: U.total(a.total) });
  const items = filas.map((f) => h("li", { class: "dg-aporte-fila" }, muestra(f), cara(f),
    h("span", { class: "dg-ln" }, f.nombre), h("span", { class: "dg-lk" }, cuanto(f))));
  const titulo = a.meta ? T("sitio.dg.aporte_t_meta", { meta: a.meta }) : T(orden ? "sitio.dg.aporte_t_etapa" : "sitio.dg.aporte_t");
  return grupoDialogo(titulo, [h("ul", { class: "dg-aporte-lista", "aria-label": T("sitio.viaje.g_leyenda") }, items),
    a.mi_tarde ? h("p", { class: "dg-nota" }, T("sitio.viaje.parte_desde_entrada")) : null]);
}

/** The bar and its legend for an `aporte` (Python's answer): one colour per person, «Otros» in gray, the biggest first. */
function disenoBarra(a, orden, id) {
  const kmDe = (km) => fmt(U.dist(km, 1), U.dist(km, 1) % 1 ? 1 : 0);
  const personas = [...a.personas].sort((x, y) => (x.puesto || 0) - (y.puesto || 0));
  const otros = a.otros && a.otros.km > 0 ? [{ km: a.otros.km, pct: a.otros.pct, color: 0, nombre: T("sitio.dg.otros_corto") }] : [];
  const todos = [...personas.map((p) => ({ ...p, nombre: p.yo ? T("sitio.viaje.g_tu") : p.nombre })), ...otros];
  const cifras = { km: kmDe(a.km), total: U.total(a.total), meta: a.meta };
  const total = T(a.meta ? "sitio.dg.aporte_total_meta" : "sitio.viaje.g_km_de", cifras);
  return DS.barraAporte({
    segmentos: todos.map((p) => ({ pct: p.pct || (a.total ? (p.km / a.total) * 100 : 0), color: p.color })),
    nombres: todos.map((p) => ({ nombre: p.nombre, km: `${kmDe(p.km)} ${U.label()}`, color: p.color })), cuantos: 3,
    total: `${total} ›`, etiqueta: `${T("sitio.dg.aporte_ver")}. ${total}`, textoMas: (n) => T("sitio.dg.aporte_mas", { n }),
    onAbrir: () => disenoHojaAporte(a, orden) });
}

// ---------- the map of a trip: dragged where it is, and on the whole screen ----------

const disenoMapas = {};   // {key: state}: one per trip («g12», «mio»), kept so a repaint of the screen finds its estado and its built maps

/** The ordered trip under way in an answer of the trip API (null for a classic route). */
function disenoTripActivo(d) {
  const viajes = ((d || {}).orden || {}).viajes || [];
  return typeof VIAJE_ORDEN === "undefined" ? null : viajes.find((x) => x.activo) || null;
}

/** The sheet of a stage tapped on the full screen map: its name, state and fact; if it is already won, a button to see its arrival
 *  again. */
function disenoHojaEtapa(m, id, estado, mapa) {
  const trip = disenoTripActivo(m.datos);
  const etapa = trip && trip.etapas.find((x) => x.id === id);
  if (!etapa) return;
  const lugar = etapa.pueblos[etapa.pueblos.length - 1];
  const verLlegada = () => {
    hoja.close();
    VIAJE_ORDEN.abrirLlegada(trip, etapa, null, { grupo: m.grupo, corredor: disenoCorredor(m) });
  };
  const ver = etapa.escena && typeof ESCENAS !== "undefined"
    ? DS.boton(`▶ ${T("sitio.viaje.orden.ver_llegada", { lugar: lugar.nombre })}`, { variante: "sec", onclick: verLlegada }) : null;
  const hoja = grupoDialogo(etapa.nombre, [h("p", {}, T(`sitio.viaje.orden.estado_${etapa.estado}`)),
    etapa.dato ? h("p", { class: "nota" }, etapa.dato) : null, ver]);
  hoja.addEventListener("close", () => {
    estado.sel = null;
    if (mapa) mapa.setSel(null);
  });
}

/** Who runs on the person's own trip (a group's runners come in the trip: `peloton`). */
const disenoCorredor = ({ grupo, datos: d }) => (grupo ? {} : { foto: d.foto, reloj: d.reloj, viste: d.viste, mascota: d.mascota });

/** What the layered maps ask of the page: whose trip it is, who runs, and the tap on a stage. */
function disenoOps(m, estado) {
  const d = m.datos;
  const corredor = disenoCorredor(m);
  return { grupo: m.grupo, corredor, quien: m.grupo ? `g${m.id}` : "p", copia: () => !!m.esCopia, personas: d.n_personas, estado,
    tocar: (id) => {
      const mapa = estado === m.estCerca ? m.cerca : m.grande;
      estado.sel = id;
      if (mapa) mapa.setSel(id);
      disenoHojaEtapa(m, id, estado, mapa);
    } };
}

/** The map nodes of an ordered trip: on the screen the close map, dragged there, with only the trail of the stage under way; the whole
 *  trip on the full screen. */
function disenoMapaOrden(m, trip) {
  const rica = typeof MAPA_GRANDE !== "undefined" && MAPA_GRANDE.tiene(trip.pais);
  m.estCerca = m.estCerca || { sel: null };
  m.estGrande = m.estGrande || { sel: null };
  const opsGrande = { ...disenoOps(m, m.estGrande), resumen: "pastilla" };
  m.completo = (frame) => {   // `frame` = [width, height] of the free screen: the layered map is built to fill it
    m.grande = rica ? MAPA_GRANDE.obtener(trip, { ...opsGrande, frame }) : null;
    return rica ? m.grande.box : VIAJE_ORDEN.mapa(trip, null, opsGrande).svg;
  };
  m.devolver = null;
  m.tipo = "orden";
  const opsCerca = { ...disenoOps(m, m.estCerca), resumen: "redondo" };
  if (!rica) return VIAJE_ORDEN.mapa(trip, trip.pieza_actual, opsCerca).svg;
  const frame = [m.caja.clientWidth || 360, m.caja.clientHeight || 280];
  m.cerca = MAPA_GRANDE.obtener(trip, { ...opsCerca, frame, onlyCurrent: true });
  return m.cerca.box;
}

/** A classic route: the map the old page draws, taken from a page built apart. It is the same node on the screen (dragged
 *  there when it opens close up) and on the full screen (with its buttons too, as today); `devolver` puts it back when the
 *  full screen closes. */
function disenoMapaClasico(m, d) {
  const apart = h("div", { class: "dg-aparte" });
  const ops = { csrf: ($("app") && $("app").dataset.csrf) || "", estado: m.estadoViaje, copia: m.esCopia,
    alElegir: () => {}, recargar: () => {},
    url: m.grupo ? `/api/grupos/${encodeURIComponent(m.id)}/viaje/elegir` : "/api/viaje/elegir" };
  const sinPasaporte = { ...d, pasaporte: null };   // the passport lives in Tu viaje only
  if (m.grupo) VIAJE.pintarGrupo(apart, sinPasaporte, ops);
  else VIAJE.pintar(apart, sinPasaporte, ops);
  const mapa = apart.querySelector(".v-mapa");
  if (!mapa) return null;
  m.tipo = "clasico";
  m.completo = () => mapa;
  m.devolver = (nodo) => m.dentro.replaceChildren(nodo);
  return mapa;
}

/** The trip's notice (the route moved to the new trip, the stamps it already counts) under the map; the slot takes no room without one. */
function disenoNota(m, aviso) {
  if (!m.nota) return;
  const texto = aviso ? [h("p", { class: "dg-aviso", role: "status" }, h("b", {}, aviso.titulo), " ", aviso.texto)] : [];
  m.nota.hidden = !aviso;
  m.nota.replaceChildren(...texto);
}

/** Paints (or repaints) the map slot with an answer of the trip API, and the bar with its `aporte`. Never blank: with nothing to draw the
 *  slot keeps its placeholder. While the full screen map is open a new answer waits for it to close. */
async function disenoPintarMapa(m, d, esCopia) {
  if (m.abierto) {
    m.pendiente = d;
    return;
  }
  const trip = disenoTripActivo(d);
  m.datos = d;
  m.esCopia = esCopia;
  if (m.alAporte) m.alAporte(d.aporte || null, !!trip);
  if (!esCopia) disenoNota(m, trip && trip.aviso);
  if (!trip && !d.ruta) return;
  const huella = JSON.stringify([d, esCopia]);
  if (m.nodo && m.huella === huella) {
    if (m.nodo.parentNode !== m.dentro) m.dentro.replaceChildren(m.nodo);
    return;
  }
  const hayPeloton = (x) => x.vista && x.vista.peloton && hayMascota(null, x.vista.peloton.corredores);
  await cargarMascotas(trip ? hayMascota(m.grupo ? null : d, (trip.peloton || {}).corredores) : (d.rutas || []).some(hayPeloton));
  const nodo = trip ? disenoMapaOrden(m, trip) : disenoMapaClasico(m, d);
  if (!nodo) return;
  m.nodo = nodo;
  m.huella = huella;
  if (nodo.parentNode !== m.dentro) m.dentro.replaceChildren(nodo);
  m.caja.classList.add("dg-lleno");
  m.caja.removeAttribute("aria-busy");
}

/** The sheets (dialogs) open right now. */
const hojasAbiertas = () => [...document.querySelectorAll("dialog")].filter((d) => d.open);

/** The full screen map: a layer over everything (the rest is `inert`), with «Cerrar»; Android back, Escape and «Cerrar» close it and the
 *  page is where it was. The map node is MOVED here (it keeps its own drag, zoom and buttons) and put back when it closes. */
function disenoAbrirCompleto(m) {
  if (m.abierto || !m.completo) return;
  const y = window.scrollY || 0;
  const opener = document.activeElement;
  const cerrar = h("button", { type: "button", class: "boton sec chico dg-cerrar" }, T("sitio.ds.cerrar"));
  const pie = h("div", { class: "dg-pleno-pie" }, ...(m.pieNodo ? m.pieNodo() : []));
  const cuerpo = h("div", { class: `dg-pleno-mapa ${m.tipo === "clasico" ? "dg-p-clasico" : ""}` });
  const etiqueta = T("sitio.dg.mapa_de", { grupo: m.nombre() });
  const capa = h("div", { class: "dg-pleno", role: "dialog", "aria-modal": "true", "aria-label": etiqueta },
    h("div", { class: "dg-pleno-cab" }, cerrar, h("b", {}, m.nombre())), cuerpo, pie);
  const hermanos = [...document.body.children].filter((el) => !el.inert);   // only what this layer makes inert is restored
  hermanos.forEach((el) => { el.inert = true; });
  document.body.classList.add("dg-pleno-abierto");
  document.body.append(capa);
  const nodo = m.completo(cuerpo.clientWidth && cuerpo.clientHeight ? [cuerpo.clientWidth, cuerpo.clientHeight] : undefined);
  cuerpo.append(nodo);
  m.abierto = true;
  // the postcard and the summary open on top of this layer with their own history entry: going back from them lands on ours again
  const alAtras = () => { if (!(history.state && history.state.dgMapa)) cerrarYa(); };
  const encima = () => (typeof RESUMEN !== "undefined" && RESUMEN.abierto()) || (typeof POSTAL !== "undefined" && POSTAL.abierta());
  const cerrarYa = () => {
    if (!m.abierto) return;
    m.abierto = false;
    hojasAbiertas().forEach((hoja) => hoja.close());   // never leave a sheet orphaned over the page
    window.removeEventListener("popstate", alAtras);
    document.removeEventListener("keydown", alTeclado, true);
    if (m.devolver) m.devolver(nodo);
    capa.remove();
    hermanos.forEach((el) => { el.inert = false; });
    document.body.classList.remove("dg-pleno-abierto");
    window.scrollTo(0, y);
    if (opener && opener.focus) opener.focus({ preventScroll: true });
    const nuevo = m.pendiente;
    m.pendiente = null;
    if (nuevo) disenoPintarMapa(m, nuevo, false);
  };
  const cerrarAl = () => {   // one history entry per opening: «Cerrar» goes back through it, like the Android back button does
    if (history.state && history.state.dgMapa) history.back();
    else cerrarYa();
  };
  const alTeclado = (ev) => {
    if (hojasAbiertas().length || encima()) return;   // while a sheet or a layer is on top, Escape and Tab belong to it
    if (ev.key === "Escape") {
      ev.preventDefault();
      cerrarAl();
    }
    if (ev.key !== "Tab") return;   // the focus stays on the layer
    const focos = [...capa.querySelectorAll("button, a[href], [tabindex='0']")].filter((el) => !el.hidden && !el.closest("[hidden]"));
    if (!focos.length) return;
    const primero = focos[0], ultimo = focos[focos.length - 1];
    if (ev.shiftKey && document.activeElement === primero) {
      ev.preventDefault();
      ultimo.focus();
    } else if (!ev.shiftKey && document.activeElement === ultimo) {
      ev.preventDefault();
      primero.focus();
    }
  };
  if (history.pushState) history.pushState({ dgMapa: m.clave }, "");
  window.addEventListener("popstate", alAtras);
  document.addEventListener("keydown", alTeclado, true);
  cerrar.addEventListener("click", cerrarAl);
  cerrar.focus({ preventScroll: true });
}

/** One map slot: the box with its reserved height, the button in its corner («Ver completo»), and the request of the trip
 *  (the phone's copy first, then the fresh answer, the ring in the corner while it comes). `clave` = «g12» or «mio». */
function disenoMapa(clave, { grupo, id, orden, nombre, pieNodo, alAporte }) {
  const m = disenoMapas[clave] || (disenoMapas[clave] = { estadoViaje: {}, clave });
  Object.assign(m, { grupo, id, pieNodo, alAporte, nombre, nodo: null, huella: "" });
  m.dentro = h("div", { class: "dg-mapa-dentro" });
  const toque = h("button", { type: "button", class: "dg-mapa-toque", "aria-label": T("sitio.dg.mapa_abrir") },
    h("span", { class: "dg-pildora" }, T("sitio.dg.ver_completo")));
  const espera = DS.esqueleto({ forma: "bloque", alto: "100%" });
  espera.classList.add("dg-mapa-esq");
  m.caja = h("div", { class: `dg-mapa ${orden ? "dg-orden" : "dg-clasico"}`, "aria-busy": "true" }, espera, m.dentro, toque);
  m.nota = h("div", { class: "dg-nota-viaje", hidden: "hidden" });
  toque.addEventListener("click", () => disenoAbrirCompleto(m));
  const aro = (on) => {
    const hay = m.caja.querySelector(".actualizando");
    if (on && !hay) m.caja.append(DS.actualizando(T("sitio.viaje.actualizando")));
    if (!on && hay) hay.remove();
  };
  const url = grupo ? `/api/grupos/${encodeURIComponent(id)}/viaje` : "/api/viaje";
  const pedir = () => cargarConCopia({ url, clave: grupo ? `g${id}` : "p", cambiar: false, alActualizar: aro, alFallar: () => {},
    pintarCopia: (d) => disenoPintarMapa(m, d, true), pintarFresco: (d) => disenoPintarMapa(m, d, false) });
  const fresco = () => { m.esCopia = false; };   // the copy was already the answer of today (or there is no other): the runners may run
  cargarViaje().then(pedir).then(fresco).catch(() => {
    m.caja.classList.add("dg-sin-mapa");
    m.caja.removeAttribute("aria-busy");
  });
  return m;
}

// ---------- the group screen ----------

/** The small notices the old card carried (the system started the route, the km it brought, since when you count) and the first week's
 *  «change route»; all the texts exist already. */
function disenoAvisos(v) {
  const llego = v.estado === "llego";
  const auto = v.auto && !llego ? T("sitio.viaje.auto_g", { ruta: v.ruta }) : "";
  const trae = v.trae ? traeTexto(v.trae, true) : "";
  const desde = v.mi_desde && !llego ? T("sitio.viaje.cuenta_desde_entrada", { fecha: fechaCorta(v.mi_desde) }) : "";
  return [auto ? h("p", { class: "dg-aviso" }, auto) : null, auto && v.cambio ? cambiarBoton(v, true) : null,
    trae ? h("p", { class: "dg-aviso" }, trae) : null, desde ? h("p", { class: "dg-aviso" }, desde) : null,
    ...cambioSemana(v, true, llego)].filter(Boolean);
}

/** The last message of the group in one row (opens the chat), with the unread number. Refilled by `llenar()` when the groups list
 *  arrives. */
function disenoFilaUltimo(id) {
  const fila = DS.filaChat({ href: `#juntos/${id}/chat`, grupo: id, textoMas: (n) => T("sitio.selector.mas", { n }) });
  fila.classList.add("dg-ultimo");
  fila.llenar = () => {
    const x = disenoDatosFila(id);
    fila.poner({ ...x, nombre: T("sitio.dg.chat_de", { grupo: x.nombre }) });
    DS.globito.poner(fila.querySelector(".globito"), x.n, T("sitio.chat.sin_leer", { n: x.n }));
  };
  fila.llenar();
  return fila;
}

/** The headline block of a group: what is left to the next place (Python's `titular`), the goal line, the notices of the first days. */
function disenoTitular(x, hoy, puede, id) {
  const titular = x.titular || null;
  if (x.pausado) {   // today's rule: only the way back in (the chat is still there)
    const ir = DS.boton(T("sitio.viaje.g_pausa_ir"), { href: `#juntos/${id}`, class: "boton grande ancha" });
    return [h("p", {}, T("sitio.viaje.g_pausa")), ir];
  }
  if (hoy && hoy.estado === "llego") {   // arrived: today's celebration card, and «choose the next trip» in its place
    const card = tarjetaCamino({ ...hoy, corto: true, monitos: false, titular });
    return puede ? [card, h("p", { class: "sn-quien" }, T("sitio.viaje.g_quien_elige")),
      DS.boton(T("sitio.viaje.elegir_siguiente"), { href: `#juntos/${id}/viaje`, class: "boton grande ancha" })] : [card];
  }
  if (hoy) {
    const meta = x.meta ? h("p", { class: "dg-meta" }, x.meta) : null;
    return [titularNodo(titular || hoy.titular, "dg-titular"), meta];
  }
  if (puede) {   // no route: the way to choose one, for who may
    return [titular ? titularNodo(titular, "dg-titular") : null, h("p", {}, T("sitio.viaje.g_sin_ruta_admin")),
      DS.boton(T("sitio.viaje.g_elegir"), { href: `#juntos/${id}/viaje`, class: "boton grande ancha" })];
  }
  return [titular ? titularNodo(titular, "dg-titular") : null,   // no route and not theirs to choose: today's text
    h("div", { class: "card viaje-hoy ancha" }, DS.ico("globo"), h("span", { class: "vh-n vh-llego" }, T("sitio.viaje.g_sin_ruta_otros")))];
}

/** The screen of one group (design on): the same two parts as the old card (`arriba` and `resto`), so Viajes lays it out as before:
 *  headline and «⋯», the map, the coloured bar, the last message; then the runs. */
function disenoTarjetaGrupo(x, ranuras) {
  const id = x.grupo_id;
  const hoy = (ui().viajes_grupo || []).find((y) => y.grupo_id === id && viajeEnCurso(y));
  const puede = x.puede_elegir !== undefined ? x.puede_elegir : x.admin;
  const nombre = () => sencilloNombre(id) || T("sitio.selector.grupo");
  const abrirMas = () => disenoHojaMas(id, nombre(), !!x.admin);
  const mas = h("button", { type: "button", class: "dg-mas", "aria-label": T("sitio.dg.mas"), onclick: abrirMas }, "⋯");
  const cab = h("div", { class: "dg-cab" }, h("div", { class: "dg-cab-txt" }, ...disenoTitular(x, hoy, puede, id).filter(Boolean)), mas);
  const partes = [cab];
  if (hoy && !x.pausado) {
    const barra = h("div", { class: "dg-barra" }, h("span", { class: "aporte-vacio", "aria-hidden": "true" }));
    const titular = x.titular || hoy.titular;
    const m = disenoMapa(`g${id}`, { grupo: true, id, orden: !!hoy.orden, nombre,
      pieNodo: () => [titular ? titularNodo(titular, "dg-titular") : null,
        m.aporte ? disenoBarra(m.aporte, m.enOrden, id) : null].filter(Boolean),
      alAporte: (a, enOrden) => {
        m.aporte = a;
        m.enOrden = enOrden;
        barra.replaceChildren(a ? disenoBarra(a, enOrden, id) : h("span", { class: "aporte-vacio", "aria-hidden": "true" }));
      } });
    partes.push(m.caja, m.nota, barra, ...disenoAvisos(hoy));   // the first days' notices and «Cambiar de ruta» go under the bar: map first
  }
  const ultimo = disenoFilaUltimo(id);
  partes.push(ultimo);
  const corr = h("div", { class: "sn-corridas" }, esqueletoCorridas());
  const dCorr = h("div", { class: "sn-corr-b" }, h("h3", { class: "sn-corr-t" }, T("sitio.gr.corr_t")), corr);
  ranuras.push({ id, nombre: h("span", { hidden: "" }, nombre()), monitos: h("div", { hidden: "" }), hoy: !!hoy, chico: ultimo,
    llenarCaras: () => ultimo.llenar(), abierto: () => false, nav: { corr, dCorr, pie: null },
    pintarDetalle: (g) => {
      const lista = listaCorridasGrupo(g, 3);
      dCorr.hidden = !lista;
      if (lista) corr.replaceChildren(...lista);
    } });
  return { arriba: h("section", { class: "sn-viaje dg-grupo ancha" }, ...partes), resto: h("section", { class: "sn-viaje ancha" }, dCorr) };
}

// ---------- Tu viaje: the same layout ----------

/** One entry of Tu viaje to something that is the person's own (passport, Mi monito, lifetime km): a clear row with what it holds. */
const disenoEntrada = (href, titulo, texto) => h("a", { class: "dg-entrada", href },
  h("span", { class: "dg-entrada-t" }, h("b", {}, titulo),
  h("small", {}, texto)), DS.ico("flecha"));

/** Tu viaje (design on): headline, the map of the trip (or «Start my trip»), then the week, the stamps and the entries to the
 *  passport (with
 *  the stamps won in groups), Mi monito and the lifetime km. `s` = ui.sencillo. */
function disenoTuViaje(s) {
  const personal = s.viajes.find((x) => x.tipo !== "grupo") || {};
  const titular = personal.titular || null;
  const v = ui().viaje || {};
  const enCurso = viajeEnCurso(v);
  const llegado = v.estado === "llego";
  const empezar = DS.boton(T("sitio.sencillo.empezar"), { href: "#viaje/mio", class: "boton grande ancha" });
  const siguiente = DS.boton(T("sitio.viaje.elegir_siguiente"), { href: "#viaje/mio", class: "boton grande ancha" });
  const nombre = () => T("sitio.selector.tu");
  const partes = [];
  if (enCurso && llegado) partes.push(h("div", { class: "dg-cab-txt" }, tarjetaViajeHoy(titular), siguiente));
  else if (enCurso) {
    const meta = personal.meta ? h("p", { class: "dg-meta" }, personal.meta) : null;   // the same goal line as a group's headline
    partes.push(h("div", { class: "dg-cab-txt" }, titularNodo(titular || v.titular, "dg-titular"), meta));
  }
  else partes.push(h("div", { class: "dg-cab-txt" }, titular ? titularNodo(titular, "dg-titular") : null, empezar));
  if (enCurso) {
    const pieNodo = () => (titular ? [titularNodo(titular, "dg-titular")] : []);
    const m = disenoMapa("mio", { grupo: false, id: "mio", orden: !!v.orden, nombre, pieNodo });
    partes.push(m.caja, m.nota);
  }
  const resto = [tuBloqueNodo(true), h("nav", { class: "dg-entradas ancha", "aria-label": T("sitio.dg.tu_entradas") },
    disenoEntrada("#viaje/mio", T("sitio.dg.tu_viajes"), T("sitio.dg.tu_viajes_x")),
    disenoEntrada("#viaje/mio/pasaporte", T("sitio.dg.tu_pasaporte"), T("sitio.dg.tu_pasaporte_x")),
    disenoEntrada("#monito", T("sitio.dg.tu_monito"), T("sitio.dg.tu_monito_x")),
    disenoEntrada("#viaje/mio", T("sitio.dg.tu_km"), T("sitio.dg.tu_km_x"))), ui().sin_grupo ? tarjetaSinGrupo() : null].filter(Boolean);
  const arriba = h("section", { class: "sn-viaje dg-grupo ancha" }, ...partes);
  return { arriba, resto: h("section", { class: "sn-viaje ancha" }, ...resto) };
}
