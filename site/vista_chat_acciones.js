// Chat del grupo, lo que se hace con un mensaje: responder con cita, editar, copiar, fijar, el menú, quién reaccionó, ir a la cita, el
// borrador y lo que cambia en mensajes viejos. La API (web/chat.py) decide; aquí solo se pinta y se pregunta. Va después de vista_chat.js
// (usa chatPost, chatPintar, chatReaccionar, modReportar...); `S` es el estado del chat grande o el adaptador del chat chico.

const CHAT_CITA_MAX = 120;
const CHAT_SALTO_PAGINAS = 20;   // pages of older messages asked for at most to reach a quoted one
const CHAT_BORRADOR = "chatBorrador:";   // + id of the person + id of the group: a draft is never shown to another account on the phone
const CHAT_RESALTE_MS = 1400;
const CHAT_FOTO_MARCA = "📷";
const chatUrl = (S) => `/api/grupos/${encodeURIComponent(S.id)}/chat`;
const chatReducido = () => !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);

// ---- The quote ----
/** The short text of a quoted message (the server cuts at 120 too). */
const chatCortar = (texto) => (texto.length <= CHAT_CITA_MAX ? texto : `${texto.slice(0, CHAT_CITA_MAX - 1).trimEnd()}…`);

/** A message as the server describes the one a reply points to: { id, yo, autor, texto, foto, borrado }. */
function chatCitaDeMensaje(m) {
  const autor = m.autor && !m.borrado ? { id: m.autor.id, nombre: m.autor.nombre } : null;
  return { id: m.id, yo: !!m.yo, autor, texto: chatCortar(m.texto || ""), foto: !!m.foto, borrado: !!m.borrado };
}

/** What DS.chatCita paints for a reply of the server (`respuesta`): the name, the text (or «Mensaje no disponible», «Mensaje borrado»,
 *  the photo mark) and the author's colour. */
function chatCitaDatos(r) {
  if (!r) return null;
  if (r.oculto) return { nombre: "", texto: T("sitio.chat.cita_oculta"), color: 0, id: r.id, disponible: false };
  const nombre = r.yo ? T("sitio.gr.f.yo") : (r.autor && r.autor.nombre) || "";
  const color = r.autor ? r.autor.id : 0;
  if (r.borrado) return { nombre, texto: T("sitio.chat.borrado"), color, id: r.id, disponible: true };
  const texto = r.foto ? (r.texto ? `${CHAT_FOTO_MARCA} ${r.texto}` : T("sitio.chat.foto_resumen")) : r.texto || "";
  return { nombre, texto, color, id: r.id, disponible: true };
}

/** The quote of a message for its bubble: tapping it goes to the original (never in the small chat or when it is not available). */
function chatCitaBurbuja(S, r, chico) {
  const datos = chatCitaDatos(r);
  if (!datos) return null;
  const onClick = !chico && datos.disponible ? () => chatIrA(S, datos.id) : null;
  return { nombre: datos.nombre, texto: datos.texto, color: datos.color, onClick, linea: chico,
    etiqueta: onClick ? T("sitio.chat.ir_cita", { nombre: datos.nombre, texto: datos.texto }) : "" };
}

// ---- Reply and edit: the bar above the box ----
const chatMensajePorId = (S, id) => S.msgs.find((x) => x.id === id) || null;

/** Draws the bar above the box for what is going on: editing, answering, or nothing. */
function chatBarraPintar(S) {
  const editando = S.editando ? chatMensajePorId(S, S.editando.id) : null;
  const respondiendo = S.respondiendo ? chatMensajePorId(S, S.respondiendo.id) || S.respondiendo : null;
  const cancelar = T("sitio.ds.cancelar");
  if (editando) {
    const cita = chatCitaDatos(chatCitaDeMensaje(editando));
    S.caja.arriba({ titulo: T("sitio.chat.editar_t"), cita, cancelar, alCancelar: () => chatCancelarBarra(S), sinFoto: true });
  } else if (respondiendo) {
    const cita = chatCitaDatos(chatCitaDeMensaje(respondiendo));
    S.caja.arriba({ cita, cancelar, alCancelar: () => chatCancelarBarra(S) });
  } else {
    S.caja.arriba(null);
  }
}

/** Swipe or «Responder»: the quote bar opens above the box and the box takes the focus. */
function chatResponder(S, m) {
  if (S.chico || m.borrado) return;
  if (S.editando) chatCancelarBarra(S);
  S.respondiendo = m;
  chatBarraPintar(S);
  S.caja.foco();
}

/** ✕ or Escape: the bar goes; cancelling an edit puts the draft back. */
function chatCancelarBarra(S) {
  if (S.editando) {
    const draft = S.borradorPrevio || { texto: "", mapa: {} };
    S.editando = null;
    S.borradorPrevio = null;
    S.caja.poner(draft.texto, draft.mapa);
    S.caja.etiquetaEnviar(T("sitio.chat.enviar"));
  }
  S.respondiendo = null;
  chatBarraPintar(S);
}

/** The text of my message as the box needs it: «@Name» in the text and {name: id} so that sending turns them back into «@{id}». */
function chatTextoEditable(S, m) {
  const texto = m.texto || "";
  const mapa = {};
  for (const [inicio, fin, tu] of m.menciones || []) {
    const name = texto.slice(inicio, fin).replace(/^@/, "");
    const member = (S.miembros || []).find((x) => x.nombre === name);
    if (member) mapa[name] = member.id;
    else if (tu && S.yo) mapa[name] = S.yo;
  }
  return { texto, mapa };
}

/** My own name, from any of my messages on screen (the server does not list me among the members). */
const chatMiNombre = (S) => {
  const mine = S.msgs.find((x) => x.yo && x.autor);
  return mine ? mine.autor.nombre : null;
};

/** The same for text that still has «@{id}» marks (what was sent): names in place of the marks. */
function chatTextoParaCaja(S, textoConFichas) {
  const mapa = {};
  const texto = textoConFichas.replace(/@\{(\d+)\}/g, (todo, id) => {
    const member = (S.miembros || []).find((x) => String(x.id) === id);
    const name = member ? member.nombre : String(S.yo) === id ? chatMiNombre(S) : null;
    if (!name) return todo;
    mapa[name] = Number(id);
    return `@${name}`;
  });
  return { texto, mapa };
}

/** «Editar»: the text of the message goes into the box under the «Editar mensaje» bar; what was being written waits. */
function chatEditar(S, m) {
  if (S.chico) return;
  if (!S.editando) S.borradorPrevio = S.caja.estado();
  S.respondiendo = null;
  S.editando = { id: m.id };
  const { texto, mapa } = chatTextoEditable(S, m);
  S.caja.poner(texto, mapa);
  S.caja.etiquetaEnviar(T("sitio.chat.guardar"));
  chatBarraPintar(S);
  S.caja.foco();
}

/** Sends an edit (the box already cleared and the draft came back). A failure puts the text back under the same bar, with the reason. */
async function chatEditarEnviar(S, textoConFichas) {
  const edit = S.editando;
  S.editando = null;
  const draft = S.borradorPrevio;
  S.borradorPrevio = null;
  if (draft) S.caja.poner(draft.texto, draft.mapa);
  S.caja.etiquetaEnviar(T("sitio.chat.enviar"));
  chatBarraPintar(S);
  try {
    const nuevo = await chatPost(`${chatUrl(S)}/${edit.id}/editar`, { texto: textoConFichas });
    if (!chatVivo(S) || !nuevo) return;
    if (chatReemplazar(S, nuevo)) chatPintar(S);
  } catch (e) {
    if (!chatVivo(S)) return;
    S.borradorPrevio = S.caja.estado();
    S.editando = edit;
    const back = chatTextoParaCaja(S, textoConFichas);
    S.caja.poner(back.texto, back.mapa);
    S.caja.etiquetaEnviar(T("sitio.chat.guardar"));
    chatBarraPintar(S);
    S.caja.error(chatTextoError(e, "sitio.chat.err_accion"));
  }
}

// ---- Copy, pin ----
/** Copies to the clipboard: the API when there is one, else the old way (the apps are WebViews). Resolves to whether it worked. */
async function chatPortapapeles(texto) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(texto);
      return true;
    }
  } catch (e) { /* refused here: the old way */ }
  const area = h("textarea", { class: "cb-copia", "aria-hidden": "true", tabindex: "-1" });
  area.value = texto;
  document.body.append(area);
  area.select();
  let ok = false;
  try { ok = !!document.execCommand("copy"); } catch (e) { ok = false; }
  area.remove();
  return ok;
}

async function chatCopiar(S, texto) {
  const ok = await chatPortapapeles(texto);
  if (ok) S.caja.aviso(T("sitio.chat.copiado"));
  else S.caja.error(T("sitio.chat.copiar_no"));
}

/** «Fijar arriba» / «Quitar de arriba»: the server keeps one pinned message per group (the bar under the header paints it). */
async function chatFijar(S, m) {
  const quitar = !!(S.fijado && S.fijado.id === m.id);
  try {
    const r = await chatPost(`${chatUrl(S)}/${m.id}/fijar`, { fijar: quitar ? "0" : "1" });
    if (!chatVivo(S)) return;
    S.fijado = (r && r.fijado) || null;
    chatFijadoPintar(S);
    S.caja.aviso((quitar ? T("sitio.chat.desfijado_ok") : chatTexto(S, "fijado_ok")));
  } catch (e) { S.caja.error(chatTextoError(e, "sitio.chat.err_accion")); }
}

// ---- The menu of a message ----
const chatPuedeEditar = (m) => !!(m.yo && m.editable_hasta && chatFecha(m.editable_hasta).getTime() > Date.now());

/** The menu of a message: the reactions on top (others' messages), then what can be done with it. The small chat has no reply, edit
 *  or pin. `ancla` is the bubble the menu sits next to. */
function chatMenu(S, m, ancla) {
  const completo = !S.chico;
  const opciones = [];
  const add = (texto, alElegir, peligro = false) => opciones.push({ texto, alElegir, peligro });
  if (completo) add(T("sitio.chat.responder"), () => chatResponder(S, m));
  if (m.texto) add(T("sitio.chat.copiar"), () => chatCopiar(S, m.texto));
  if (completo) {
    const fijado = !!(S.fijado && S.fijado.id === m.id);
    add(T(fijado ? "sitio.chat.desfijar" : "sitio.chat.fijar"), () => chatFijar(S, m));
  }
  if (completo && chatPuedeEditar(m)) add(T("sitio.chat.editar"), () => chatEditar(S, m));
  if (m.puede_borrar) add(T(m.yo ? "sitio.chat.borrar_mio" : "sitio.chat.borrar"), () => chatConfirmarBorrar(S, m), true);
  if (!m.yo) add(T("sitio.mod.reportar"), () => modReportar(m.foto ? "chat_foto" : "chat_mensaje", m.id, () => chatQuitar(S, m)), true);
  if (!m.yo && m.autor && m.autor.id) {
    add(T("sitio.mod.bloquear"), () => modBloquear(m.autor.id, m.autor.nombre, () => chatQuitarDe(S, m.autor.id), m.id), true);
  }
  if (!opciones.length) return;
  const mine = (m.reacciones || []).find((r) => r.mia);
  S.menu = true;   // the list is not repainted while it is open
  try {
    DS.chatMenuFlotante({
      ancla: ancla || document.body, derecha: m.yo, emojis: m.yo ? [] : S.emojis, elegido: mine ? mine.emoji : "",
      onEmoji: (emoji) => chatReaccionar(S, m, emoji), etiquetaEmoji: (emoji) => T("sitio.chat.reaccionar_con", { emoji }),
      opciones, etiqueta: T(m.yo ? "sitio.chat.menu_mio" : "sitio.chat.reaccionar"),
      alCerrar: () => {
        S.menu = false;
        if (S === chatS) chatPedirYa();   // what came while the menu was open
      },
    });
  } catch (e) {
    S.menu = false;
    throw e;
  }
}

// ---- Who reacted ----
/** The sheet of a message's reactions: face, name and emoji of each person; your own row takes your reaction off. */
function chatQuienReacciono(S, m) {
  const filas = [];
  for (const r of m.reacciones || []) for (const quien of r.quien || []) filas.push({ ...quien, emoji: r.emoji });
  if (!filas.length) return;
  const row = (p) => {
    const nombre = p.yo ? T("sitio.gr.f.yo") : p.nombre;
    const cara = DS.avatar({ iniciales: chatIniciales(p.nombre || "?"), color: p.id, foto: p.foto });
    const texto = h("span", { class: "cb-quien-t" }, nombre, p.yo ? h("small", {}, T("sitio.chat.quitar_reaccion")) : null);
    const content = [cara, texto, h("em", { "aria-hidden": "true" }, p.emoji)];
    if (!p.yo) return h("div", { class: "cb-quien", role: "listitem" }, ...content);
    const quitar = () => {
      dialog.close();
      chatReaccionar(S, m, p.emoji);
    };
    const label = `${nombre}: ${p.emoji}. ${T("sitio.chat.quitar_reaccion")}`;
    return h("button", { type: "button", class: "cb-quien", role: "listitem", "aria-label": label, onclick: quitar }, ...content);
  };
  const dialog = grupoDialogo(T("sitio.chat.reaccionaron"), h("div", { class: "cb-quienes", role: "list" }, filas.map(row)));
}

// ---- Going to a quoted message ----
const chatFilaDe = (S, id) => (S.items ? S.items.querySelector(`[data-id="${id}"]`) || chatFilaDeAlbum(S, id) : null);

/** Scrolls the list so that the row is in the middle and flashes it for a moment. */
function chatCentrar(S, row) {
  const box = S.lista.getBoundingClientRect();
  const rect = row.getBoundingClientRect();
  const top = S.lista.scrollTop + (rect.top - box.top) - (box.height - rect.height) / 2;
  S.alFondo = false;
  S.lista.scrollTo({ top: Math.max(0, top), behavior: chatReducido() ? "auto" : "smooth" });
  row.classList.remove("cb-resalta");
  void row.offsetWidth;
  row.classList.add("cb-resalta");
  setTimeout(() => row.classList.remove("cb-resalta"), CHAT_RESALTE_MS);
}

/** A tap on a quote: goes to the original. If it is not loaded, older pages are asked for (`antes` + `hasta`, 20 at most). If it cannot
 *  be found, the box's one-line slot says so. */
async function chatIrA(S, id) {
  if (S.yendo || !chatVivo(S)) return;
  S.yendo = true;
  try {
    let row = chatFilaDe(S, id);
    for (let pages = 0; !row && pages < CHAT_SALTO_PAGINAS && S.hayAnteriores && S.msgs.length; pages++) {
      const oldest = Math.min(...S.msgs.map((x) => x.id));
      const mas = await grupoGet(`${chatUrl(S)}?antes=${oldest}&hasta=${id}`);
      if (!chatVivo(S)) return;
      const added = chatSumar(S, mas.mensajes || []);
      S.hayAnteriores = !!mas.anteriores;
      chatPintar(S, { delta: true });
      row = chatFilaDe(S, id);
      if (!added) break;
    }
    if (row) chatCentrar(S, row);
    else S.caja.aviso(T("sitio.chat.cita_no_esta"));
  } catch (e) {
    S.caja.error(chatTextoError(e, "sitio.chat.err_accion"));
  } finally {
    S.yendo = false;
  }
}

// ---- The draft of each group, in this phone ----
const chatBorradorClave = (S) => `${CHAT_BORRADOR}${S.yo}:${S.id}`;

/** The draft saved for this group and this account ({ texto, mapa }), or null. */
function chatBorradorLeer(S) {
  if (!S.yo) return null;
  try {
    const saved = JSON.parse(localStorage.getItem(chatBorradorClave(S)));
    if (!saved || typeof saved.t !== "string" || !saved.t) return null;
    return { texto: saved.t, mapa: saved.m && typeof saved.m === "object" ? saved.m : {} };
  } catch (e) { /* none, or unreadable */ }
  return null;
}

/** Saves what is in the box (not while editing a message: that text is not a draft); an empty box clears it. */
function chatBorradorGuardar(S) {
  if (!S.yo || S.editando) return;
  const { texto, mapa } = S.caja.estado();
  try {
    if (texto.trim()) localStorage.setItem(chatBorradorClave(S), JSON.stringify({ t: texto, m: mapa }));
    else localStorage.removeItem(chatBorradorClave(S));
  } catch (e) { /* private window or full: the draft is just not kept */ }
}

function chatBorradorBorrar(S) {
  if (!S.yo) return;
  try { localStorage.removeItem(chatBorradorClave(S)); } catch (e) { /* nothing to clear */ }
}

// ---- What changes in an old message (edited, deleted, reactions) ----
/** Puts the server's copy of a message in its place; true if it really changed. The messages that quote it show its new text. */
function chatReemplazar(S, nuevo) {
  const i = S.msgs.findIndex((x) => x.id === nuevo.id);
  if (i < 0) return false;
  let changed = false;
  if (JSON.stringify(S.msgs[i]) !== JSON.stringify(nuevo)) {
    S.msgs[i] = nuevo;
    changed = true;
  }
  if (nuevo.tipo !== "auto") changed = chatActualizarCitas(S, nuevo) || changed;
  if (S.respondiendo && S.respondiendo.id === nuevo.id) {
    S.respondiendo = nuevo;
    if (nuevo.borrado) S.respondiendo = null;
    chatBarraPintar(S);
  }
  if (S.editando && S.editando.id === nuevo.id && (nuevo.borrado || !nuevo.editable_hasta)) chatCancelarBarra(S);
  return changed;
}

/** The replies on screen that point to `original` take its new text (or «Mensaje borrado»). */
function chatActualizarCitas(S, original) {
  let changed = false;
  const fresh = chatCitaDeMensaje(original);
  S.msgs.forEach((m, i) => {
    if (!m.respuesta || m.respuesta.oculto || m.respuesta.id !== original.id) return;
    if (JSON.stringify(m.respuesta) === JSON.stringify(fresh)) return;
    S.msgs[i] = { ...m, respuesta: fresh };
    changed = true;
  });
  return changed;
}

/** The `cambios` of a poll: messages replaced by id, deleted notices dropped. True if something on screen really changed. */
function chatAplicarCambios(S, cambios) {
  let changed = false;
  for (const c of cambios || []) {
    const i = S.msgs.findIndex((x) => x.id === c.id);
    if (i < 0) continue;
    if (c.tipo === "auto" && c.borrado) {
      S.msgs.splice(i, 1);
      changed = true;
    } else if (chatReemplazar(S, c)) {
      changed = true;
    }
  }
  return changed;
}

// ---- The «N unread» line ----
/** Where the line goes: before the first message of someone else that the person has not read, with how many there are. `leido` is the
 *  last id read (null when the server had no row: then `sinLeer`, the count of the groups list, says how many from the end). */
function chatInicioNoLeidos(msgs, leido, sinLeer) {
  const ajenos = msgs.filter((m) => m.tipo !== "auto" && !m.yo && !m.borrado);
  const sin = typeof leido === "number" ? ajenos.filter((m) => m.id > leido) : ajenos.slice(Math.max(0, ajenos.length - (sinLeer || 0)));
  return sin.length ? { id: sin[0].id, n: sin.length } : null;
}
