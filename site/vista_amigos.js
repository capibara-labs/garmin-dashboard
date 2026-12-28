// The parts of Chats besides the groups: direct messages (in the same list as the groups), the friends' activity and the people (search,
// requests, friends, suggestions). Python decides everything (`/api/amigos`, `/api/amigos/chats`, `/api/personas/buscar`, the feed);
// here it is only painted. Loads after vista_grupos_nuevo.js (the Chats screen) and vista_perfil.js (`perfilMensaje`, `perfilCompartir`).

const amigosCache = { chats: null, chatsDesde: 0, lista: null, listaVuelo: null, chatsVuelo: null };
const AMIGOS_FRESCO_MS = 4000;    // a list asked this recently is not asked again just for entering a screen
const AMIGOS_BUSCA_MIN = 3;
const AMIGOS_BUSCA_ESPERA = 300;
const AMIGOS_CAMPO = "ch-buscar";

const amigosDatos = () => ((datos && datos.ui && datos.ui.diseno_grupos) || {});
/** Requests waiting for an answer: the list when it was asked (it is exact), else what data.json said. */
const amigosPedidosN = () => (amigosCache.lista ? (amigosCache.lista.solicitudes || []).length : amigosDatos().pedidos || 0);
const amigosN = () => (amigosCache.lista ? (amigosCache.lista.amigos || []).length : amigosDatos().amigos || 0);
const amigosHay = () => amigosN() > 0 || amigosPedidosN() > 0;
const amigosSinLeer = () => (amigosCache.chats || []).reduce((suma, x) => suma + (x.sin_leer > 0 ? x.sin_leer : 0), 0);
/** The direct conversation with this container id (null when it is not a direct one or the list is not here yet). */
const amigosChatDe = (id) => (amigosCache.chats || []).find((x) => x.chat !== null && String(x.chat) === String(id)) || null;
const amigosNombreCompleto = (p) => [p.nombre, p.apellido].filter(Boolean).join(" ");
const amigosCara = (persona) => ({ foto: persona.foto || null, color: persona.id, iniciales: perfilIniciales(persona.nombre) });

/** Asks for the direct conversations once at a time; the answer goes to the cache and the tab number. `fresco`: a cache younger than
 *  that many ms is enough. Never throws: it gives the cache (null when nothing ever arrived). */
function amigosChatsPedir(fresco = 0) {
  if (amigosCache.chatsVuelo) return amigosCache.chatsVuelo;
  if (fresco && amigosCache.chats && Date.now() - amigosCache.chatsDesde < fresco) return Promise.resolve(amigosCache.chats);
  amigosCache.chatsVuelo = grupoGet("/api/amigos/chats").then((lista) => {
    lista.forEach((x) => { if (x.chat !== null && grupoLeidos.delete(String(x.chat))) x.sin_leer = 0; });
    amigosCache.chats = lista;
    amigosCache.chatsDesde = Date.now();
    pintarPuntoViajes();
    return lista;
  }).catch(() => amigosCache.chats).finally(() => { amigosCache.chatsVuelo = null; });
  return amigosCache.chatsVuelo;
}

/** Asks for the people lists once at a time (friends, requests, sent, suggestions). Never throws: it gives the cache. */
function amigosListaPedir() {
  if (amigosCache.listaVuelo) return amigosCache.listaVuelo;
  amigosCache.listaVuelo = grupoGet("/api/amigos").then((lista) => {
    amigosCache.lista = lista;
    pintarPuntoViajes();
    return lista;
  }).catch(() => amigosCache.lista).finally(() => { amigosCache.listaVuelo = null; });
  return amigosCache.listaVuelo;
}

/** Whatever was kept about people is old (data.json came again): the next look asks again. */
function amigosOlvidar() {
  amigosCache.lista = null;
}

/** Is container `id` one of the direct conversations of this person? Known from the caches without asking when possible: a group of
 *  mine is in data.json; only an id that is neither asks the direct list (a push link opened cold). */
async function amigosEsDirecto(id) {
  if (amigosChatDe(id)) return true;
  const mios = (amigosDatos().chats || []).map(String);
  if (mios.includes(String(id)) || (grupoCache.lista || []).some((x) => String(x.id) === String(id))) return false;
  await amigosChatsPedir();
  return !!amigosChatDe(id);
}

// ---------- Mensajes: the groups and the direct conversations in one list ----------

/** The moment of the newest message of a group (the cache of `/api/grupos` carries the last twenty); null when it is not known. */
function amigosHoraGrupo(id) {
  const x = (grupoCache.lista || []).find((y) => String(y.id) === String(id));
  const mensajes = (x && x.chat && x.chat.ultimos) || [];
  const ultimo = mensajes[mensajes.length - 1];
  return ultimo && ultimo.creado ? chatFecha(ultimo.creado).getTime() : null;
}

/** What a direct row says: the person's name and face, the last line (mine starts with «Tú:») and the unread number. */
function amigosDatosFila(x) {
  const nombre = x.persona.nombre;
  const u = x.ultimo;
  const texto = u ? u.texto || (u.foto ? T("sitio.chat.foto_resumen") : "") : "";
  const resumen = u ? (u.yo ? `${T("sitio.gr.f.yo")}: ${texto}` : texto) : T("sitio.ch.sin_directos");
  const n = x.sin_leer > 0 ? x.sin_leer : 0;
  return { nombre, caras: [amigosCara(x.persona)], mas: 0, resumen, n,
    etiqueta: [T("sitio.ch.chat_con", { nombre }), resumen, n > 0 ? T("sitio.chat.sin_leer", { n }) : ""].filter(Boolean).join(". ") };
}

/** The row of a direct conversation (made once, then refilled). A friend with no conversation yet opens it when tapped (the server
 *  makes it the first time). */
function amigosFilaDirecta(x, filas) {
  const clave = `d${x.persona.id}`;
  const datosFila = amigosDatosFila(x);
  if (!filas[clave]) {
    filas[clave] = DS.filaChat({ href: "#chats", grupo: x.chat === null ? undefined : x.chat, ...datosFila });
    filas[clave].addEventListener("click", (ev) => {
      const actual = filas[clave].entrada;
      if (actual.chat !== null) return;
      ev.preventDefault();
      perfilMensaje(actual.persona, null);
    });
  }
  const fila = filas[clave];
  fila.entrada = x;
  fila.setAttribute("href", x.chat === null ? "#chats" : `#juntos/${x.chat}/chat`);
  if (x.chat !== null) fila.querySelector(".globito").dataset.grupo = String(x.chat);
  fila.poner(datosFila);
  DS.globito.poner(fila.querySelector(".globito"), datosFila.n, T("sitio.chat.sin_leer", { n: datosFila.n }));
  return fila;
}

/** Every row of Mensajes in its order: what has a message, newest first (groups and friends together); then the groups with none, in
 *  Python's order; then the friends with nothing written yet (the server's order). */
function amigosFilasMezcladas(filas, filaDeGrupo) {
  const grupos = disenoChatIds().map((id, orden) => ({ fila: () => filaDeGrupo(id, filas), hora: amigosHoraGrupo(id), orden }));
  const directos = (amigosCache.chats || []).map((x, orden) => ({ fila: () => amigosFilaDirecta(x, filas),
    hora: x.ultimo ? chatFecha(x.ultimo.creado).getTime() : null, orden: grupos.length + orden }));
  const con = [...grupos, ...directos].filter((x) => x.hora !== null).sort((a, b) => b.hora - a.hora || a.orden - b.orden);
  const sin = [...grupos, ...directos].filter((x) => x.hora === null).sort((a, b) => a.orden - b.orden);
  return [...con, ...sin].map((x) => x.fila());
}

// ---------- the people part ----------

/** One person row: the face and name (a link to the profile), a small line and what is on the right. */
function amigosFila(persona, linea, fin) {
  const nombre = amigosNombreCompleto(persona);
  const cara = DS.avatar({ iniciales: perfilIniciales(persona.nombre), color: persona.id, foto: persona.foto || null });
  const quien = h("a", { class: "am-quien", href: `#persona/${persona.id}`, "aria-label": T("sitio.ch.ver_perfil", { nombre }) },
    cara, h("span", { class: "am-txt" }, h("b", {}, nombre), h("small", {}, linea || "")));
  return h("div", { class: "am-fila" }, quien, h("span", { class: "am-fin" }, ...[].concat(fin || []).filter(Boolean)));
}

/** One call to /api/amigos/<id>/<verbo>; then `alTerminar(relacion)` (the row repaints) and the lists are asked again in silence. */
async function amigosAccion(persona, verbo, boton, exito, alTerminar) {
  const hacer = async () => {
    const respuesta = await chatPost(`/api/amigos/${persona.id}/${verbo}`, {});
    return { relacion: respuesta && respuesta.relacion };   // without an `ok` key: `accion` must not take it for a Response
  };
  const res = await accion(boton, hacer, { clave: `amistad-${persona.id}`, exito });
  if (!res.ok) return res;
  if (alTerminar) alTerminar(res.json && res.json.relacion);
  if (verbo === "aceptar" || verbo === "quitar") amigosChatsPedir();
  perfilOlvidar(persona.id);
  amigosListaPedir().then(() => {
    if (!chatsRaiz().hidden && chatsRaiz().dataset.parte === "amigos") amigosPintarSecciones();
  });
  return res;
}

/** The button of a row by `relacion` (the server's word): message, «Enviada» (taps cancel it), «Aceptar» or «Agregar». */
function amigosBoton(persona, relacion, alCambiar) {
  const nombre = perfilPrimerNombre(persona.nombre);
  const hacer = (verbo, exito) => (ev) => amigosAccion(persona, verbo, ev.currentTarget, exito, alCambiar);
  if (relacion === "yo") return null;
  if (relacion === "amigo") {
    return DS.boton("", { variante: "sec", chico: true, ico: "chat", "aria-label": T("sitio.ch.mensaje_a", { nombre }),
      onclick: (ev) => perfilMensaje(persona, ev.currentTarget) });
  }
  if (relacion === "pidio") {
    return [DS.boton(T("sitio.ch.aceptar"), { chico: true, onclick: hacer("aceptar", T("sitio.pf.t_aceptada", { nombre })) }),
      DS.boton(T("sitio.pf.ahora_no"), { variante: "sec", chico: true, onclick: hacer("rechazar", T("sitio.pf.t_ahora_no")) })];
  }
  if (relacion === "enviada") {
    return DS.boton(T("sitio.ch.enviada"), { variante: "sec", chico: true, "aria-label": T("sitio.ch.cancelar_a", { nombre }),
      onclick: hacer("cancelar", T("sitio.pf.t_cancelada")) });
  }
  return DS.boton(T("sitio.ch.agregar"), { chico: true, onclick: hacer("pedir", T("sitio.pf.t_pedida", { nombre })) });
}

/** A row with the button of `relacion`; when an action ends the button follows the relation the server answered. */
function amigosFilaConBoton(persona, linea, relacion) {
  const fila = amigosFila(persona, linea, []);
  const fin = fila.querySelector(".am-fin");
  const poner = (nueva) => fin.replaceChildren(...[].concat(amigosBoton(persona, nueva || relacion, poner)).filter(Boolean));
  poner(relacion);
  return fila;
}

const amigosSeccion = (titulo, ...filas) => [h("h3", { class: "ch-sec" }, titulo), h("div", { class: "card am-lista" }, ...filas)];

/** The sections under the search box, from the cached lists (the order of the sample): requests, friends, sent, suggestions, the link. */
function amigosPintarSecciones() {
  const caja = document.getElementById("ch-secciones");
  const l = amigosCache.lista;
  if (!caja || !l) return;
  const secciones = [];
  const filaDe = amigosFilaConBoton;
  if ((l.solicitudes || []).length) {
    secciones.push(...amigosSeccion(T("sitio.ch.quieren"), ...l.solicitudes.map((p) => filaDe(p, `@${p.usuario}`, "pidio"))));
  }
  const vacio = h("p", { class: "pers-oculto am-vacio" }, T("sitio.ch.sin_amigos"));
  secciones.push(...amigosSeccion(T("sitio.ch.tus_amigos"), ...((l.amigos || []).length
    ? l.amigos.map((p) => filaDe(p, `@${p.usuario}`, "amigo")) : [vacio])));
  if ((l.enviadas || []).length) {
    secciones.push(...amigosSeccion(T("sitio.ch.enviadas"), ...l.enviadas.map((p) => filaDe(p, `@${p.usuario}`, "enviada"))));
  }
  if ((l.sugeridas || []).length) {
    secciones.push(...amigosSeccion(T("sitio.ch.de_grupos"),
      ...l.sugeridas.map((p) => filaDe(p, T("sitio.ch.en_grupo", { grupo: p.grupo }), "ninguna"))));
  }
  secciones.push(DS.boton(T("sitio.ch.invitar"), { variante: "sec", class: "boton sec ch-invitar", onclick: amigosInvitar }));
  caja.replaceChildren(...secciones);
}

/** «Invitar con una liga»: the same share sheet as one's own profile (`perfilCompartir`); needs the @usuario, which the profile has. */
async function amigosInvitar(ev) {
  const res = await accion(ev.currentTarget, async () => {
    const mio = perfilCache.yo || await perfilGet(perfilUrl("yo"));
    perfilCache.yo = mio;
    return mio;
  }, { clave: "amigos-invitar" });
  if (!res.ok) return;
  if (!res.json.usuario) {
    avisarAccion(T("sitio.ch.sin_usuario"), true);
    return;
  }
  perfilCompartir(res.json);
}

/** The search: more than two letters (the server's own rule), a short wait after typing, and an answer that comes late is dropped. */
function amigosBuscador(resultados, secciones) {
  const campo = h("input", { type: "search", class: "coments-caja ch-campo", id: AMIGOS_CAMPO, autocomplete: "off",
    placeholder: T("sitio.ch.buscar_ph"), "aria-label": T("sitio.ch.buscar_et") });
  let espera = null;
  let turno = 0;
  const limpio = () => campo.value.trim().replace(/^@/, "").replace(/[._\s-]/g, "");
  const mostrar = (nodos) => {
    resultados.replaceChildren(...nodos);
    resultados.hidden = !nodos.length;
    secciones.hidden = !!nodos.length;
  };
  const resultado = (p) => amigosFilaConBoton(p, `@${p.usuario}`, p.relacion);
  const buscar = async () => {
    const mio = ++turno;
    if (limpio().length < AMIGOS_BUSCA_MIN) {
      mostrar([]);
      return;
    }
    mostrar([h("p", { class: "pers-oculto", role: "status" }, T("sitio.ch.buscando"))]);
    try {
      const r = await grupoGet(`/api/personas/buscar?q=${encodeURIComponent(campo.value.trim())}`);
      if (mio !== turno) return;
      const filas = (r.personas || []).map(resultado);
      const nadie = h("p", { class: "pers-oculto", role: "status" }, T("sitio.ch.sin_res"));
      mostrar([h("div", { class: "card am-lista" }, ...(filas.length ? filas : [nadie]))]);
    } catch (e) {
      if (mio !== turno) return;
      const tope = !!e && /: 429$/.test(e.message || "");
      mostrar([h("p", { class: "coments-error", role: "alert" }, T(tope ? "sitio.ch.busca_tope" : "sitio.ch.busca_err"))]);
    }
  };
  campo.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(buscar, AMIGOS_BUSCA_ESPERA);
  });
  return campo;
}

function amigosParte(cuerpo) {
  const resultados = h("div", { class: "am-resultados", hidden: "", "aria-live": "polite" });
  const secciones = h("div", { id: "ch-secciones", class: "am-secciones" }, DS.esqueletoPagina("filas", T("sitio.ch.cargando")));
  cuerpo.replaceChildren(amigosBuscador(resultados, secciones), resultados, secciones);
  if (amigosCache.lista) amigosPintarSecciones();
  amigosListaPedir().then((lista) => {
    if (!secciones.isConnected) return;
    if (!lista) {
      const reintentar = () => amigosParte(cuerpo);
      secciones.replaceChildren(DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: T("sitio.gr.err"), onReintentar: reintentar }));
      return;
    }
    amigosPintarSecciones();
  });
}

// ---------- Actividad: what the friends did ----------

const amigosActividadCache = { items: null, siguiente: null };

function amigosActividadPintar(cuerpo, items, siguiente) {
  const aviso = h("div", { "aria-live": "polite" });
  const lista = h("div", { class: "pers-acts" });
  const mas = h("div", { class: "feed-mas" });
  let cursor = siguiente;
  const filas = (nuevos) => nuevos.map((it) => feedFila(it, aviso, true));
  const botonMas = () => DS.boton(T("sitio.gr.feed_mas"), { variante: "sec", chico: true, onclick: verMas });
  const pintarMas = () => mas.replaceChildren(...(cursor ? [botonMas()] : []));
  const verMas = async (ev) => {
    ev.currentTarget.disabled = true;
    try {
      const r = await grupoGet(`/api/juntos/feed?amigos=1&antes=${encodeURIComponent(cursor)}`);
      lista.append(...filas(r.items));
      cursor = r.siguiente;
    } catch (e) { aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: T("sitio.gr.feed_err") })); }
    pintarMas();
  };
  if (!items.length) {
    cuerpo.replaceChildren(DS.estadoVacio({ icono: "personas", titulo: T("sitio.ch.act_vacio_t"), texto: T("sitio.ch.act_vacio_x") }));
    return;
  }
  lista.append(...filas(items));
  pintarMas();
  cuerpo.replaceChildren(h("section", { class: "juntos-feed", "aria-label": T("sitio.ch.actividad") }, aviso, lista, mas));
}

async function amigosActividad(cuerpo) {
  const c = amigosActividadCache;
  if (c.items) amigosActividadPintar(cuerpo, c.items, c.siguiente);
  else cuerpo.replaceChildren(DS.esqueletoPagina("filas", T("sitio.ch.cargando")));
  try {
    const r = await grupoGet("/api/juntos/feed?amigos=1");
    if (!feedCache.emojis.length) feedCache.emojis = r.emojis || [];
    c.items = r.items;
    c.siguiente = r.siguiente;
    if (cuerpo.isConnected && chatsRaiz().dataset.parte === "actividad") amigosActividadPintar(cuerpo, r.items, r.siguiente);
  } catch (e) {
    if (c.items || !cuerpo.isConnected) return;
    const reintentar = () => amigosActividad(cuerpo);
    cuerpo.replaceChildren(DS.errorCarga({ titulo: T("sitio.gr.err_t"), texto: textoError(e, "sitio.gr.err"), onReintentar: reintentar }));
  }
}

// ---------- the header and the way out of a direct chat ----------

/** The row above a direct chat: «←», the person's face and name (a tap opens the profile) and the mute bell. No «Mapa»: no group. */
function amigosAtrasDirecto(M, destino) {
  const persona = M.directo;
  const atras = DS.boton("←", { variante: "texto", chico: true, class: "boton texto chico dg-flecha",
    "aria-label": T("sitio.dg.volver_chats"), onclick: () => { location.hash = destino; } });
  const cara = persona ? DS.avatar({ iniciales: perfilIniciales(persona.nombre), color: persona.id, foto: persona.foto || null })
    : DS.esqueleto({ forma: "circulo", ancho: "2em", alto: "2em" });
  const nombre = persona ? h("b", { class: "dg-atras-n" }, persona.nombre) : DS.esqueleto({ forma: "linea", ancho: "8em" });
  const quien = persona ? h("a", { class: "dm-quien", href: `#persona/${persona.id}` }, cara, nombre)
    : h("span", { class: "dm-quien" }, cara, nombre);
  if (persona) quien.setAttribute("aria-label", T("sitio.ch.ver_perfil", { nombre: persona.nombre }));
  M.atras.replaceChildren(atras, quien, ...(M.S ? [disenoCampana(M)] : []));
  M.atras.classList.add("dg-atras", "dm-atras");
  M.cab.hidden = true;
}

/** The conversation is not allowed any more (no longer friends, blocked): say so kindly and go back to the list. */
function amigosYaNo(M) {
  amigosCache.chats = null;
  amigosChatsPedir();
  avisarAccion(T("sitio.dm.fuera"), true);
  if (M && grupoMontadoVivo(M.id)) M.panelChat.replaceChildren(DS.estadoVacio({ icono: "personas", titulo: T("sitio.dm.fuera_t"),
    texto: T("sitio.dm.fuera"), accion: { texto: T("sitio.dg.volver_chats"), href: "#chats" } }));
  location.hash = "#chats";
}
