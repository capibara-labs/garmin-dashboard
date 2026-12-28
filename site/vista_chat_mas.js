// Chat del grupo, lo último (docs/PLAN_CHAT_WHATSAPP.md, fase 3): varias fotos juntas (el álbum), «escribiendo…», la barra de arriba
// (renglón de abajo del título, lupa y buscador), el mensaje fijado y la búsqueda. La API (web/chat.py) decide; aquí solo se pinta y se
// pregunta. Va después de vista_chat_acciones.js (usa chatPost, chatPintar, chatIrA, chatFijar, chatPedirYa...); `S` es el estado del chat
// grande o, en el álbum, el adaptador del chat chico.

const CHAT_ESCRIBE_MS = 5000;   // while the last key is newer than this, the poll says «I am typing» (the server keeps it 7 s)
const CHAT_BUSCAR_ESPERA_MS = 250;
const CHAT_BUSCAR_MIN = 2;      // letters before the server is asked
const CHAT_ALBUM_MAX = 10;      // photos of one album (the server's limit)

// ---- The album: photos sent together are separate messages that share `album`; they are painted as ONE bubble ----
/** A random album key the server accepts (8 to 36 letters, numbers or hyphens). */
function chatAlbumId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

/** The album key of a message (or of one in flight) when it is a photo of one; null otherwise. */
function chatAlbumDe(item) {
  if (item.pendiente) return item.pendiente.album || null;
  if (item.tipo === "auto" || item.borrado) return null;
  return item.album && item.foto ? item.album : null;
}

const chatMismoAutor = (a, b) => (a.yo || b.yo ? !!(a.yo && b.yo) : !!(a.autor && b.autor && a.autor.id === b.autor.id));

/** Joins the photos of one album that sit next to each other (same author) into the entry of the first one: `{ ...first, grupo: [...] }`.
 *  A deleted message in the middle of an album leaves no hole; a hidden one is simply not in the list; an album cut by the page or by
 *  another message in between paints as what is there. An album of one photo stays a normal message. */
function chatAgrupar(items) {
  const out = [];
  let i = 0;
  while (i < items.length) {
    const first = items[i];
    const key = chatAlbumDe(first);
    i += 1;
    if (!key) {
      out.push(first);
      continue;
    }
    const grupo = [first];
    while (i < items.length) {
      let next = i;
      while (next < items.length && items[next].borrado) next += 1;
      const item = items[next];
      if (!item || chatAlbumDe(item) !== key || !chatMismoAutor(first, item)) break;
      grupo.push(item);
      i = next + 1;
    }
    out.push(grupo.length > 1 ? { ...first, grupo } : first);
  }
  return out;
}

const chatAlbumNombre = (item) => (item.yo ? T("sitio.gr.f.yo") : (item.autor && item.autor.nombre) || "");

function chatAlbumQuitar(S, p) {
  chatPendienteQuitar(S, p);
  chatRepintarPend(S);
}

/** One photo of the grid: the server's, or one in flight (dimmed; with its own «Reintentar» / «Quitar» when it failed). */
function chatAlbumFoto(S, item, i, total) {
  const alt = T("sitio.chat.album_foto", { i: i + 1, n: total, nombre: chatAlbumNombre(item) });
  if (!item.pendiente) return { url: item.foto.url, alt };
  const p = item.pendiente;
  return {
    url: p.vista, alt, estado: p.estado === "fallo" ? "fallo" : "enviando",
    accion: T(p.sinReintento ? "sitio.chat.album_quitar" : "sitio.chat.album_reintentar"),
    alAccion: p.sinReintento ? () => chatAlbumQuitar(S, p) : () => chatPendienteReintentar(S, p),
  };
}

/** The menu of one photo opened from the viewer: only what is about that photo (delete, report). Reactions, reply, pin and edit are
 *  the bubble's and act on the first message of the album. */
function chatFotoMenu(S, m) {
  if (!m || m.pendiente) return;
  const opciones = [];
  if (m.puede_borrar) {
    const texto = T(m.yo ? "sitio.chat.borrar_mio" : "sitio.chat.borrar");
    opciones.push({ texto, peligro: true, alElegir: () => chatConfirmarBorrar(S, m) });
  }
  if (!m.yo) {
    const alQuitar = () => chatQuitar(S, m);
    opciones.push({ texto: T("sitio.mod.reportar"), peligro: true, alElegir: () => modReportar("chat_foto", m.id, alQuitar) });
  }
  if (!opciones.length) return;
  const fila = chatFilaDe(S, m.id);
  const ancla = fila ? fila.querySelector(".cb-burbuja") : null;
  S.menu = true;   // the list is not repainted while it is open
  try {
    DS.chatMenuFlotante({
      ancla: ancla || document.body, derecha: !!m.yo, opciones, etiqueta: T("sitio.chat.opciones_foto"),
      alCerrar: () => {
        S.menu = false;
        if (S === chatS) chatPedirYa();
      },
    });
  } catch (e) {
    S.menu = false;
    throw e;
  }
}

/** What DS.burbujaChat needs to paint a group as one grid: the photos, the label and what a tap does (the viewer, on that photo). */
function chatAlbumDatos(S, grupo) {
  const fotos = grupo.map((item, i) => chatAlbumFoto(S, item, i, grupo.length));
  const nombre = chatAlbumNombre(grupo[0]);
  const abrir = (indice) => DS.visorFoto({
    fotos: fotos.map((f) => ({ url: f.url, alt: f.alt })), indice, opciones: T("sitio.chat.opciones_foto"),
    alOpciones: (i) => chatFotoMenu(S, grupo[i]),
  });
  return { fotos, etiqueta: T("sitio.chat.album_aria", { n: grupo.length, nombre }), alAbrir: abrir };
}

/** After the bubble of a group is built: the ids it holds (a quote or a search result may point to any of them), and the state of the
 *  photos still on their way (the reason of a failure goes under the grid). */
function chatAlbumMarcar(S, nodo, grupo) {
  if (!grupo) return;
  const ids = grupo.filter((x) => !x.pendiente).map((x) => x.id);
  if (ids.length) nodo.dataset.albumids = ids.join(" ");
  const pendientes = grupo.filter((x) => x.pendiente).map((x) => x.pendiente);
  if (!pendientes.length) return;
  nodo.dataset.pend = pendientes[0].tmp;
  if (pendientes.some((p) => p.estado !== "fallo")) nodo.setAttribute("aria-busy", "true");
  const fallo = pendientes.find((p) => p.estado === "fallo" && p.motivo);
  if (fallo) nodo.querySelector(".cb-col").append(h("p", { class: "cb-motivo", role: "alert" }, fallo.motivo));
}

/** The row of the album that holds message `id` when it is not the first one (the row carries the first one's id). */
function chatFilaDeAlbum(S, id) {
  if (!S.items) return null;
  const clave = String(id);
  const filas = [...S.items.querySelectorAll("[data-albumids]")];   // a NodeList has no `find` in a browser
  return filas.find((fila) => fila.dataset.albumids.split(" ").includes(clave)) || null;
}

/** Sends what the box had when it held several photos (or one, or none): the first carries the caption and the quote, all share `album`.
 *  Each photo is its own message in the same queue (in order, one at a time, retried one by one). */
function chatEnviarNuevo(S, texto, foto, vista, fotos) {
  const varias = fotos && fotos.length > 1 ? fotos.slice(0, CHAT_ALBUM_MAX) : null;
  const album = varias ? chatAlbumId() : null;
  const lista = varias || [{ blob: foto, vista }];
  const citada = S.respondiendo;
  const nuevos = lista.map((f, i) => chatPendienteCrear(S, i ? "" : texto, f.blob, f.vista, i ? null : citada, album));
  S.respondiendo = null;
  S.raya = null;   // answering is reading: the «unread» line goes, as in WhatsApp
  S.escribioEn = 0;
  chatBarraPintar(S);
  chatBorradorBorrar(S);
  S.novedad = Date.now();
  chatPintar(S, { abajo: true });
  nuevos.forEach((p) => chatPendienteEnviar(S, p));
}

// ---- «Is typing…» ----
const chatMarcaViva = (S) => !!S.escribioEn && Date.now() - S.escribioEn < CHAT_ESCRIBE_MS;

/** The poll adds `&escribiendo=1` while the person typed in the last few seconds. */
const chatMarcaEscribiendo = (S) => (chatMarcaViva(S) && !S.editando ? "&escribiendo=1" : "");

/** A key in the box. Only the first one after being idle (or after sending) asks for one extra poll, so the others see it at once; the
 *  rest of the time the normal poll carries the mark. An emptied box or an edit is not «typing». If a poll is on its way, no second one
 *  goes in parallel: when it did not carry the mark, one more follows it. */
function chatEscribioTecla(S) {
  const texto = S.caja.valor().trim();
  if (S.editando || !texto) {
    S.escribioEn = 0;
    return;
  }
  const quieto = !chatMarcaViva(S);
  S.escribioEn = Date.now();
  if (!quieto) return;
  if (!S.vuelo) chatPedirYa();
  else if (!S.vueloMarca) S.marcaPendiente = true;
}

/** Whatever is under the title: who is typing, else who is in the group. */
function chatSubtituloTexto(S) {
  const nombres = S.escriben || [];
  if (nombres.length === 1) return T("sitio.chat.escribe_uno", { a: nombres[0] });
  if (nombres.length === 2) return T("sitio.chat.escribe_dos", { a: nombres[0], b: nombres[1] });
  if (nombres.length > 2) return T("sitio.chat.escribe_varias");
  if (S.M.directo !== undefined) return "";   // a talk of two has no list of people to say
  const miembros = (S.miembros || []).map((x) => x.nombre);
  return miembros.length ? T("sitio.chat.integrantes", { nombres: miembros.join(", ") }) : T("sitio.chat.solo_tu");
}

function chatSubtituloPintar(S) {
  if (!S.sub) return;
  const texto = chatSubtituloTexto(S);
  if (S.sub.textContent !== texto) S.sub.textContent = texto;
  S.sub.classList.toggle("escribe", !!(S.escriben && S.escriben.length));
}

/** The names that came with a poll (`escribiendo`). */
function chatEscribenPoner(S, nombres) {
  const nuevos = Array.isArray(nombres) ? nombres : [];
  if (JSON.stringify(nuevos) === JSON.stringify(S.escriben || [])) return;
  S.escriben = nuevos;
  chatSubtituloPintar(S);
}

// ---- The pinned message ----
/** The one-line bar under the header: tap goes to the message, ✕ takes it off (for the whole group). Hidden when nothing is pinned. */
function chatFijadoArmar(S) {
  S.fijadoTexto = h("span", { class: "chat-fijado-texto" });
  const ir = h("button", { type: "button", class: "chat-fijado-ir", onclick: () => {
    if (S.fijado) chatIrA(S, S.fijado.id);
  } }, DS.ico("fijar"), S.fijadoTexto);
  S.fijadoIr = ir;
  const quita = h("button", { type: "button", class: "chat-icono chat-fijado-quita", "aria-label": T("sitio.chat.desfijar"),
    onclick: () => {
      if (S.fijado) chatFijar(S, { id: S.fijado.id });
    } }, DS.ico("cerrar"));
  S.fijadoBarra = h("div", { class: "chat-fijado", hidden: "" }, ir, quita);
  return S.fijadoBarra;
}

/** Paints the bar from `S.fijado`. Nothing changes if it is the same; when it appears or leaves, the list is moved the same distance
 *  it shrank or grew, so what the person is reading stays where it was. */
function chatFijadoPintar(S) {
  if (!S.fijadoBarra) return;
  const datos = S.fijado ? chatCitaDatos(S.fijado) : null;
  const texto = datos ? `${datos.nombre}: ${datos.texto}` : "";
  const clave = datos ? `${S.fijado.id}|${texto}` : "";
  if (S.fijadoClave === clave) return;
  S.fijadoClave = clave;
  const antes = S.lista ? S.lista.clientHeight : 0;
  S.fijadoBarra.hidden = !datos;
  S.fijadoTexto.textContent = texto;
  S.fijadoIr.setAttribute("aria-label", datos ? T("sitio.chat.fijado_aria", { texto }) : "");
  const despues = S.lista ? S.lista.clientHeight : 0;
  if (S.lista && antes && despues && antes !== despues) S.lista.scrollTop += antes - despues;
}

// ---- Search ----
/** Lower case without accents, like the server (`_plano`): one character at a time, so each letter of the result knows where it came
 *  from in the original text. */
const chatPlanoChar = (c) => c.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "");
const chatPlano = (texto) => Array.from(String(texto)).map(chatPlanoChar).join("");

/** The stretches [inicio, fin) of `texto` that hold `buscado` (already plain), accents and case ignored. */
function chatCoincidencias(texto, buscado) {
  let plano = "";
  const desde = [];
  const hasta = [];
  let en = 0;
  for (const c of texto) {
    const parte = chatPlanoChar(c);
    for (let k = 0; k < parte.length; k++) {
      desde.push(en);
      hasta.push(en + c.length);
    }
    plano += parte;
    en += c.length;
  }
  const tramos = [];
  let at = buscado ? plano.indexOf(buscado) : -1;
  while (at >= 0) {
    tramos.push([desde[at], hasta[at + buscado.length - 1]]);
    at = plano.indexOf(buscado, at + buscado.length);
  }
  return tramos;
}

/** The text nodes under `nodo`, each with the element that holds it. */
function chatTextosDe(nodo, out = []) {
  for (const hijo of nodo.childNodes) {
    if (hijo.nodeType === 3) out.push({ texto: hijo, padre: nodo });
    else if (hijo.nodeType === 1) chatTextosDe(hijo, out);
  }
  return out;
}

/** Puts a `<mark>` (built with nodes) on each stretch of the text nodes under `nodo` that matches. */
function chatResaltarNodo(nodo, buscado, actual) {
  for (const { texto, padre } of chatTextosDe(nodo)) {
    const cadena = texto.data;
    const tramos = chatCoincidencias(cadena, buscado);
    if (!tramos.length) continue;
    let desde = 0;
    for (const [inicio, fin] of tramos) {
      if (inicio > desde) padre.insertBefore(document.createTextNode(cadena.slice(desde, inicio)), texto);
      const clase = actual ? "chat-resalte actual" : "chat-resalte";
      padre.insertBefore(h("mark", { class: clase }, cadena.slice(inicio, fin)), texto);
      desde = fin;
    }
    if (desde < cadena.length) padre.insertBefore(document.createTextNode(cadena.slice(desde)), texto);
    texto.remove();
  }
}

/** While a search is open, the words that match are marked in every painted message (the list was just built: the nodes are fresh). */
function chatResaltar(S) {
  const busca = S.busca;
  if (!busca || !S.items) return;
  const buscado = chatPlano(busca.q);
  if (buscado.length < CHAT_BUSCAR_MIN) return;
  const actual = busca.i >= 0 ? String(busca.ids[busca.i]) : "";
  S.items.querySelectorAll(".cb-texto").forEach((texto) => {
    const fila = texto.closest(".cb");
    chatResaltarNodo(texto, buscado, !!fila && fila.dataset.id === actual);
  });
}

function chatBuscarEstado(S) {
  const busca = S.busca;
  if (!busca) return;
  let texto = "";
  if (busca.listo) {
    texto = busca.ids.length ? T("sitio.chat.buscar_cuenta", { i: busca.i + 1, n: busca.ids.length }) : T("sitio.chat.buscar_nada");
  }
  S.buscaCuenta.textContent = texto;
  S.buscaAnt.disabled = !(busca.i >= 0 && busca.i < busca.ids.length - 1);
  S.buscaSig.disabled = !(busca.i > 0);
}

/** Goes to the result `busca.i` (the first one is the newest): repaints so its words are the strong ones, then jumps there. */
function chatBuscarIr(S) {
  const busca = S.busca;
  if (!busca || busca.i < 0) return;
  chatBuscarEstado(S);
  chatPintar(S);
  chatIrA(S, busca.ids[busca.i]);
}

/** `paso` +1 goes to an older result, -1 to a newer one. */
function chatBuscarMover(S, paso) {
  const busca = S.busca;
  if (!busca) return;
  const nuevo = busca.i + paso;
  if (nuevo < 0 || nuevo >= busca.ids.length) return;
  busca.i = nuevo;
  chatBuscarIr(S);
}

/** Asks the server. An answer that comes after the text changed (or the search closed) is dropped. */
async function chatBuscarPedir(S, busca) {
  const marca = busca.seq;
  try {
    const r = await grupoGet(`${chatUrl(S)}/buscar?q=${encodeURIComponent(busca.q)}`);
    if (S.busca !== busca || busca.seq !== marca || !chatVivo(S)) return;
    busca.ids = (r.resultados || []).map((x) => x.id);
    busca.i = busca.ids.length ? 0 : -1;
    busca.listo = true;
    chatBuscarIr(S);
    chatBuscarEstado(S);
  } catch (e) {
    if (S.busca === busca && busca.seq === marca && chatVivo(S)) S.caja.error(T("sitio.chat.buscar_err"));
  }
}

/** The box changed: the old results go, the words are marked right away, and the server is asked after a short wait (2 letters or more). */
function chatBuscarCambio(S) {
  const busca = S.busca;
  if (!busca) return;
  clearTimeout(busca.timer);
  busca.q = S.campoBusca.value.trim();
  busca.seq += 1;
  busca.ids = [];
  busca.i = -1;
  busca.listo = false;
  chatBuscarEstado(S);
  chatPintar(S);
  if (chatPlano(busca.q).length < CHAT_BUSCAR_MIN) return;
  busca.timer = setTimeout(() => chatBuscarPedir(S, busca), CHAT_BUSCAR_ESPERA_MS);
}

function chatBuscarAbrir(S) {
  if (S.busca) return;
  S.busca = { q: "", ids: [], i: -1, seq: 0, timer: 0, listo: false };
  S.campoBusca.value = "";
  S.quien.hidden = true;
  S.lupa.hidden = true;
  S.buscador.hidden = false;
  chatBuscarEstado(S);
  S.campoBusca.focus();
}

/** Closing leaves the chat as it was: the marks go, the list stays where it is and keeps getting new messages. */
function chatBuscarCerrar(S) {
  const busca = S.busca;
  if (!busca) return;
  clearTimeout(busca.timer);
  S.busca = null;
  S.campoBusca.value = "";
  S.buscador.hidden = true;
  S.quien.hidden = false;
  S.lupa.hidden = false;
  chatPintar(S);
  S.lupa.focus();
}

function chatBuscadorArmar(S) {
  S.campoBusca = h("input", { type: "search", class: "chat-busca-campo", placeholder: T("sitio.chat.buscar_ph"),
    "aria-label": T("sitio.chat.buscar"), autocomplete: "off", enterkeyhint: "search" });
  S.campoBusca.addEventListener("input", () => chatBuscarCambio(S));
  S.campoBusca.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      chatBuscarMover(S, 1);
    } else if (e.key === "Escape") {
      e.preventDefault();
      chatBuscarCerrar(S);
    }
  });
  S.buscaCuenta = h("output", { class: "chat-busca-cuenta", "aria-live": "polite" });
  const boton = (clase, nombre, icono, alTocar) => h("button", {
    type: "button", class: `chat-icono ${clase}`, "aria-label": nombre, onclick: alTocar,
  }, DS.ico(icono));
  S.buscaAnt = boton("chat-ant", T("sitio.chat.buscar_ant"), "flecha-abajo", () => chatBuscarMover(S, 1));
  S.buscaSig = boton("chat-sig", T("sitio.chat.buscar_sig"), "flecha-abajo", () => chatBuscarMover(S, -1));
  const cierra = boton("chat-cierra", T("sitio.chat.buscar_cerrar"), "cerrar", () => chatBuscarCerrar(S));
  return h("div", { class: "chat-buscador", role: "search", hidden: "" }, S.campoBusca, S.buscaCuenta, S.buscaAnt, S.buscaSig, cierra);
}

/** The bar above the list: the line under the title (who is typing or who is in the group) and the magnifier; the search box takes their
 *  place. Its height never changes. */
function chatBarraArmar(S) {
  S.sub = h("p", { class: "chat-sub", "aria-live": "polite" });
  S.quien = h("div", { class: "chat-quien" }, S.sub);
  S.lupa = h("button", { type: "button", class: "chat-icono chat-lupa", "aria-label": T("sitio.chat.buscar"),
    onclick: () => chatBuscarAbrir(S) }, DS.ico("buscar"));
  S.buscador = chatBuscadorArmar(S);
  chatSubtituloPintar(S);
  return h("div", { class: "chat-barra" }, S.quien, S.lupa, S.buscador);
}
