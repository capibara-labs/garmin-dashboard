"""Chat like WhatsApp, phase 2 (screen): swipe and menu, quotes, edit, copy, reactions sheet, links, name colours, tail, big emojis, the
«N unread» line and the round arrow, drafts, the changes feed, and the small chat. Runs the whole site in node (dom_sitio.js)."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_chat_optimista import _correr

SITE = Path(__file__).resolve().parent.parent / "site"

# On top of the fake network of test_chat_optimista: polls answer with `cambios`/`reloj`, `antes=&hasta=` pages come from `paginas`, and the
# edit/pin/reaction POSTs answer with what the test queued in `respuestas`.
EXTRA = """
const llamadas = [];
const pollCambios = [];
const paginas = [];
const respuestas = [];
const enviados = [];
let relojServidor = "2026-12-27T20:00:00";
const antesDeExtra = globalThis.fetch;
const sobre = (cuerpo) => Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: async () => cuerpo });
globalThis.fetch = (url, opciones = {}) => {
  const metodo = (opciones.method || "GET").toUpperCase();
  const texto = String(url);
  if (metodo === "GET") llamadas.push(texto);
  if (metodo === "GET" && /\\/chat\\?despues=/.test(texto)) {
    return sobre({ mensajes: servidor.splice(0), cambios: pollCambios.splice(0), reloj: relojServidor, fijado: null, anteriores: false });
  }
  if (metodo === "GET" && /\\/chat\\?antes=\\d+&hasta=\\d+/.test(texto)) return sobre(paginas.shift() || { mensajes: [], anteriores: false });
  if (metodo === "POST" && /\\/chat\\/\\d+\\/(editar|fijar|reaccion)$/.test(texto)) {
    enviados.push({ url: texto, campos: camposDe(opciones.body) });
    return sobre(respuestas.shift() || {});
  }
  return antesDeExtra(url, opciones);
};
const mensaje = (id, extra = {}) => ({
  id, tipo: "persona", yo: false, texto: `m${id}`, borrado: false, creado: new Date(Date.now() - (1000 - id) * 1000).toISOString(),
  autor: { id: 7, nombre: "Beto", foto: null }, reacciones: [], puede_borrar: false, ...extra,
});
const poner = (lista) => {
  chatS.pend = [];
  chatS.raya = null;
  chatS.msgs = lista;
  chatS.ultimo = Math.max(...lista.map((m) => m.id));
  chatS.cursor = chatS.ultimo;
  chatPintar(chatS, { abajo: true });
};
const fila = (id) => document.querySelector(`#grupo-chat .chat-items .cb[data-id="${id}"]`);
const toque = (nodo, tipo, x, y, extra = {}) => nodo.toca(tipo, { pointerType: "touch", pointerId: 1, button: 0, clientX: x, clientY: y, ...extra });
const desliza = (nodo, x0, dx, y = 300) => {
  toque(nodo, "pointerdown", x0, y);
  toque(nodo, "pointermove", x0 + dx, y);
  toque(nodo, "pointerup", x0 + dx, y);
};
const barra = () => document.querySelector("#grupo-chat .cc-arriba");
const menuAbierto = () => document.querySelector("dialog.cbm");
const opcionesMenu = () => [...document.querySelectorAll("dialog.cbm .cbm-op")].map((b) => b.textContent);
const futuro = () => new Date(Date.now() + 600000).toISOString().replace("Z", "");
"""


def _pantalla(web_ctx, guion, ruta=lambda m: f"#juntos/{m.gid}/chat"):
    return _correr(web_ctx, ruta, EXTRA + guion)


def test_swipe_right_opens_the_reply_bar_and_the_sent_message_and_the_retry_carry_the_quote(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
poner([mensaje(1), mensaje(2, { texto: "¿Salimos mañana?" })]);
const dos = fila(2);
desliza(dos, 100, 50);                        // 50 * 0.7 = 35: short of the 46 that triggers it
out.corto = !!chatS.respondiendo;
desliza(dos, 10, 90);                         // starts in the first 24 px: the iPhone back gesture's place
out.borde = !!chatS.respondiendo;
desliza(dos, 200, -90);                       // to the left: nothing
out.izquierda = !!chatS.respondiendo;
toque(dos, "pointerdown", 100, 300); toque(dos, "pointermove", 100, 330); toque(dos, "pointermove", 190, 330); toque(dos, "pointerup", 190, 330);
out.vertical = !!chatS.respondiendo;          // the finger went up or down first: the list scrolls
toque(dos, "pointerdown", 100, 300, { pointerType: "mouse" }); toque(dos, "pointermove", 190, 300, { pointerType: "mouse" });
toque(dos, "pointerup", 190, 300, { pointerType: "mouse" });
out.raton = !!chatS.respondiendo;
toque(dos, "pointerdown", 100, 300); toque(dos, "pointermove", 130, 300);
out.arrastrando = { gesto: chatS.gesto, mueve: dos.querySelector(".cb-col").style.transform, listo: dos.querySelector(".cb-resp").className };
toque(dos, "pointermove", 400, 300);
out.tope = dos.querySelector(".cb-col").style.transform;                 // never past 72 px
out.listoAlFinal = dos.querySelector(".cb-resp").classList.contains("lista");
toque(dos, "pointerup", 400, 300);
out.suelta = { gesto: chatS.gesto, transform: dos.querySelector(".cb-col").style.transform, responde: chatS.respondiendo && chatS.respondiendo.id };
out.barra = { visible: !barra().hidden, texto: barra().textContent, aria: !!barra().querySelector("button[aria-label]") };
const enviarTexto = escribeYa("#grupo-chat", "ahí nos vemos");
await asentar(4);
out.campos = cola[0].campos;
const enCamino = document.querySelector("#grupo-chat .cb.enviando .cb-cita");
out.citaEnCamino = enCamino && enCamino.textContent;
out.barraCerrada = barra().hidden;
cola.shift().no(new Error("sin red"));
await asentar(20);
document.querySelector("#grupo-chat .cb-reintentar").click();
await asentar(6);
out.reintento = cola[0].campos;
return out;
""")
    assert not out["corto"] and not out["borde"] and not out["izquierda"] and not out["vertical"] and not out["raton"]
    assert out["arrastrando"] == {"gesto": True, "mueve": "translateX(21px)", "listo": "cb-resp"}
    assert out["tope"] == "translateX(72px)" and out["listoAlFinal"]
    assert out["suelta"] == {"gesto": False, "transform": "", "responde": 2}
    assert out["barra"]["visible"] and "¿Salimos mañana?" in out["barra"]["texto"] and "Beto" in out["barra"]["texto"] and out["barra"]["aria"]
    assert out["campos"]["respuesta_a"] == "2" and out["campos"]["texto"] == "ahí nos vemos"
    assert "¿Salimos mañana?" in out["citaEnCamino"] and out["barraCerrada"]
    assert out["reintento"]["respuesta_a"] == "2"   # a failed message keeps its quote on retry


def test_a_swipe_does_not_open_the_photo_or_the_menu_and_a_long_press_does_not_open_the_photo(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
poner([mensaje(1, { foto: { url: "/f.jpg", ancho: 4, alto: 3 }, texto: "" })]);
const uno = fila(1);
const cuerpo = uno.querySelector(".cb-burbuja");
const clics = [];
const foto = uno.querySelector(".cb-foto");
foto.addEventListener("click", () => clics.push("foto"));
desliza(uno, 100, 90);
uno.toca("click", { target: foto });
out.menuTrasDeslizar = !!menuAbierto();
out.clicTrasDeslizar = uno.escuchas.click ? uno.escuchas.click.length : 0;
// a long press: the menu opens, and on release the photo does not
toque(uno, "pointerdown", 100, 300, { target: cuerpo });
await asentar(10);
out.menuTrasPresion = !!menuAbierto();
out.puedeAbrirFoto = (() => { foto.click(); return clics.length; })();
return out;
""")
    assert out["menuTrasDeslizar"] is False and out["menuTrasPresion"] is True
    assert out["clicTrasDeslizar"] >= 1   # the click that follows a swipe is swallowed once, then the listener goes away


def test_long_press_right_click_and_the_dots_open_the_menu_with_what_each_message_allows(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const yo = chatS.miembros[0].id;
poner([mensaje(1, { puede_borrar: true }), mensaje(2, { yo: true, autor: { id: 1, nombre: "Ana" }, editable_hasta: futuro(), puede_borrar: true }),
  mensaje(3, { yo: true, autor: { id: 1, nombre: "Ana" }, puede_borrar: true }), mensaje(4, { foto: { url: "/f.jpg", ancho: 4, alto: 3 }, texto: null })]);
const abrir = async (id) => {
  const cuerpo = fila(id).querySelector(".cb-burbuja");
  toque(fila(id), "pointerdown", 100, 300, { target: cuerpo });
  await asentar(10);
  return { opciones: opcionesMenu(), reacciones: document.querySelectorAll("dialog.cbm .cbm-reacs button").length };
};
const cerrar = () => menuAbierto().toca("keydown", { key: "Escape" });
out.ajeno = await abrir(1);
out.focoEnMenu = document.activeElement && document.activeElement.className;
cerrar();
out.cerroConEscape = !menuAbierto();
out.mio = await abrir(2);
cerrar();
out.mioViejo = await abrir(3);                  // past editable_hasta: no «Editar»
cerrar();
out.soloFoto = await abrir(4);                  // no text: no «Copiar»
cerrar();
// right click once (Android also fires it on the long press): one menu, not two
toque(fila(1), "pointerdown", 100, 300, { pointerType: "mouse", button: 2 });
fila(1).querySelector(".cb-burbuja").toca("contextmenu");
fila(1).querySelector(".cb-burbuja").toca("contextmenu");
out.menus = document.querySelectorAll("dialog.cbm").length;
cerrar();
// the old dots button
fila(1).querySelector(".cb-mas").click();
out.conPuntos = !!menuAbierto();
const ancla = menuAbierto();
// tap outside right away is ignored (the finger of the long press is still lifting), later it closes
ancla.toca("click", { target: ancla });
out.seguiaAbierto = !!menuAbierto();
const hasta = Date.now() + 380;
while (Date.now() < hasta) { /* the 350 ms of grace */ }
ancla.toca("click", { target: ancla });
out.cerroAlTocarFuera = !menuAbierto();
// the mouse never starts a long press
toque(fila(1), "pointerdown", 100, 300, { target: fila(1).querySelector(".cb-burbuja"), pointerType: "mouse" });
await asentar(10);
out.raton = !!menuAbierto();
// a dialog like the others: a label, and the focus goes back to where it was
const boton = fila(1).querySelector(".cb-mas");
boton.focus();
boton.click();
out.etiqueta = menuAbierto().getAttribute("aria-label");
menuAbierto().toca("keydown", { key: "Escape" });
out.foco = document.activeElement === boton;
return out;
""")
    assert out["ajeno"]["opciones"] == ["Responder", "Copiar", "Fijar arriba", "Borrar", "Reportar", "Bloquear"] and out["ajeno"]["reacciones"] == 8
    assert out["mio"]["opciones"] == ["Responder", "Copiar", "Fijar arriba", "Editar", "Borrar mi mensaje"] and out["mio"]["reacciones"] == 0
    assert out["mioViejo"]["opciones"] == ["Responder", "Copiar", "Fijar arriba", "Borrar mi mensaje"]
    assert out["soloFoto"]["opciones"] == ["Responder", "Fijar arriba", "Reportar", "Bloquear"]
    assert out["cerroConEscape"] and out["menus"] == 1 and out["conPuntos"]
    assert out["seguiaAbierto"] and out["cerroAlTocarFuera"] and not out["raton"]
    assert out["etiqueta"] and out["foco"]


def test_the_menu_sits_next_to_the_bubble_and_inside_the_screen_and_the_list_waits_while_it_or_a_swipe_is_open(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
poner([mensaje(1), mensaje(2)]);
const cuerpo = fila(1).querySelector(".cb-burbuja");
cuerpo.getBoundingClientRect = () => ({ top: 20, bottom: 60, left: 0, right: 100, width: 100, height: 40 });
toque(fila(1), "pointerdown", 100, 300, { target: cuerpo });
await asentar(10);
out.debajo = menuAbierto().querySelector(".cbm-caja").style.top;
menuAbierto().toca("keydown", { key: "Escape" });
cuerpo.getBoundingClientRect = () => ({ top: 700, bottom: 780, left: 0, right: 100, width: 100, height: 80 });
toque(fila(1), "pointerdown", 100, 300, { target: cuerpo });
await asentar(10);
out.arriba = menuAbierto().querySelector(".cbm-caja").style.top;
// while the menu is open a poll does not repaint: it is asked for again on closing
servidor.push(mensaje(50, { texto: "llegó con el menú abierto" }));
const antes = llamadas.filter((u) => /despues=/.test(u)).length;
await chatPreguntar(chatS);
out.sinPregunta = llamadas.filter((u) => /despues=/.test(u)).length === antes;
menuAbierto().toca("keydown", { key: "Escape" });
await asentar(8);
out.alCerrar = !!fila(50);
// the same with a swipe in progress
servidor.push(mensaje(51, { texto: "llegó con el dedo puesto" }));
toque(fila(2), "pointerdown", 100, 300); toque(fila(2), "pointermove", 160, 300);
await chatPreguntar(chatS);
out.duranteDeslizar = !!fila(51);
toque(fila(2), "pointerup", 160, 300);
await asentar(8);
out.alSoltar = !!fila(51);
return out;
""")
    assert out["debajo"] == "68px" and out["arriba"] == "592px"
    assert out["sinPregunta"] and out["alCerrar"]
    assert out["duranteDeslizar"] is False and out["alSoltar"]


def test_copy_uses_the_clipboard_then_the_old_way_and_says_copied(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
poner([mensaje(1, { texto: "texto para copiar" })]);
const copiar = async () => {
  toque(fila(1), "pointerdown", 100, 300, { target: fila(1).querySelector(".cb-burbuja") });
  await asentar(10);
  [...document.querySelectorAll("dialog.cbm .cbm-op")].find((b) => b.textContent === "Copiar").click();
  await asentar(4);
  return document.querySelector("#grupo-chat .cc-error").textContent;
};
const escritos = [];
navigator.clipboard.writeText = (t) => { escritos.push(t); return Promise.resolve(); };
out.api = await copiar();
out.escrito = escritos;
navigator.clipboard.writeText = () => Promise.reject(new Error("no"));
let orden = null;
document.execCommand = (o) => { orden = o; return true; };
out.viejo = await copiar();
out.orden = orden;
document.execCommand = () => false;
out.fallo = await copiar();
return out;
""")
    assert out["api"] == "Copiado" and out["escrito"] == ["texto para copiar"]
    assert out["viejo"] == "Copiado" and out["orden"] == "copy"
    assert out["fallo"].startswith("No se pudo copiar")


def test_edit_loads_the_text_with_mentions_sends_ids_marks_edited_and_cancel_restores_the_draft(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const beto = chatS.miembros[0];
const texto = `Hola @${beto.nombre} ¿vienes?`;
const propio = (extra = {}) => mensaje(2, { yo: true, autor: { id: 1, nombre: "Ana" }, texto, menciones: [[5, 6 + beto.nombre.length, false]],
  editable_hasta: futuro(), puede_borrar: true, ...extra });
poner([mensaje(1), propio()]);
const campo = document.querySelector("#grupo-chat textarea");
campo.value = "borrador a medias";
campo.toca("input");
const abrirEditar = async () => {
  toque(fila(2), "pointerdown", 100, 300, { target: fila(2).querySelector(".cb-burbuja") });
  await asentar(10);
  [...document.querySelectorAll("dialog.cbm .cbm-op")].find((b) => b.textContent === "Editar").click();
};
await abrirEditar();
out.barra = { visible: !barra().hidden, texto: barra().textContent };
out.enCaja = campo.value;
out.sinFoto = document.querySelector("#grupo-chat .cc-adjuntar").disabled;
campo.toca("keydown", { key: "Escape" });
out.cancelado = { barra: barra().hidden, caja: campo.value, foto: document.querySelector("#grupo-chat .cc-adjuntar").disabled };
await abrirEditar();
respuestas.push(propio({ texto: `Hola @${beto.nombre} ¿vienes hoy?`, editado: true, menciones: [[5, 6 + beto.nombre.length, false]] }));
campo.value = `Hola @${beto.nombre} ¿vienes hoy?`;
document.querySelector("#grupo-chat form").toca("submit");
await asentar(8);
out.enviado = enviados[0];
out.hora = fila(2).querySelector(".cb-hora").textContent;
out.texto = fila(2).querySelector(".cb-texto").textContent;
out.borradorVuelve = campo.value;
out.barraCerrada = barra().hidden;
out.posts = cola.length;   // an edit is not a new message
return out;
""")
    assert out["barra"]["visible"] and out["barra"]["texto"].startswith("Editar mensaje") and out["enCaja"].startswith("Hola @")
    assert out["sinFoto"] is True
    assert out["cancelado"] == {"barra": True, "caja": "borrador a medias", "foto": False}
    assert re.fullmatch(r"/api/grupos/\d+/chat/2/editar", out["enviado"]["url"])
    assert re.fullmatch(r"Hola @\{\d+\} ¿vienes hoy\?", out["enviado"]["campos"]["texto"])   # the mention went as @{id}
    assert out["hora"].startswith("editado · ") and out["texto"].endswith("hoy?")
    assert out["borradorVuelve"] == "borrador a medias" and out["barraCerrada"] and out["posts"] == 0


def test_a_failed_edit_puts_the_text_back_under_the_bar(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
poner([mensaje(2, { yo: true, autor: { id: 1, nombre: "Ana" }, texto: "original", editable_hasta: futuro() })]);
const campo = document.querySelector("#grupo-chat textarea");
chatEditar(chatS, chatS.msgs[0]);
campo.value = "cambiado";
const anterior = globalThis.fetch;
globalThis.fetch = (url, o = {}) => (/editar$/.test(String(url))
  ? Promise.resolve({ ok: false, status: 400, headers: { get: () => "application/json" }, json: async () => ({ error: "Ya pasó el tiempo", codigo: "tarde" }),
    clone() { return this; } })
  : anterior(url, o));
document.querySelector("#grupo-chat form").toca("submit");
await asentar(8);
out.caja = campo.value;
out.barra = !barra().hidden;
out.error = document.querySelector("#grupo-chat .cc-error").textContent;
return out;
""")
    assert out["caja"] == "cambiado" and out["barra"] and out["error"]


def test_a_reaction_chip_opens_the_sheet_with_who_reacted_and_your_own_row_takes_it_off(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const reacciones = [{ emoji: "👏", n: 2, mia: true, quien: [{ id: 7, nombre: "Beto", foto: null, yo: false }, { id: 1, nombre: "Ana", foto: null, yo: true }] },
  { emoji: "🔥", n: 1, mia: false, quien: [{ id: 8, nombre: "Cora", foto: null, yo: false }] }];
poner([mensaje(1, { reacciones })]);
fila(1).querySelector(".reac").click();
const hoja = document.querySelector("dialog.dialogo[open]");
out.titulo = hoja.querySelector(".dl-t").textContent;
out.filas = [...hoja.querySelectorAll(".cb-quien")].map((f) => f.querySelector(".cb-quien-t").textContent + f.querySelector("em").textContent);
out.propiaEsBoton = hoja.querySelectorAll("button.cb-quien").length;
respuestas.push(mensaje(1, { reacciones: [{ emoji: "🔥", n: 1, mia: false, quien: reacciones[1].quien }] }));
hoja.querySelector("button.cb-quien").click();
await asentar(6);
out.enviado = enviados[0];
out.chips = [...fila(1).querySelectorAll(".reac")].length;
return out;
""")
    assert out["titulo"] == "Quién reaccionó"
    assert [re.sub(r"\s+", " ", f) for f in out["filas"]] == ["Beto👏", "TúToca para quitarla👏", "Cora🔥"]
    assert out["propiaEsBoton"] == 1
    assert re.fullmatch(r"/api/grupos/\d+/chat/1/reaccion", out["enviado"]["url"]) and out["enviado"]["campos"]["emoji"] == "👏"
    assert out["chips"] == 1


def test_links_become_safe_anchors_next_to_mentions_and_hostile_text_stays_text(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const trozos = (t) => DS.chatLigar(t).map((n) => (typeof n === "string" ? n : { texto: n.textContent, href: n.getAttribute("href"),
  target: n.getAttribute("target"), rel: n.getAttribute("rel") }));
out.externa = trozos("mira https://ejemplo.com/a?b=1&c=2.");
out.pelada = trozos("entra a ejemplo.com ya");
out.propia = trozos("ve ahilallevas.com/aprende y https://ahilallevas.test/#viaje");
out.parentesis = trozos("(ver ejemplo.com)");
out.correo = trozos("escribe a juan@ejemplo.com");
out.palabra = trozos("el ejemplo.comida está rica");
out.javascript = trozos("javascript:alert(1) y http://javascript:alert(1)");
out.otroEsquema = trozos("ftp://ejemplo.com/x data:text/html,hola");
out.comillas = trozos('https://ejemplo.com/"><img src=x onerror=alert(1)>');
poner([mensaje(1, { texto: "@Beto mira ejemplo.com @Cora <img src=x onerror=alert(1)>", menciones: [[0, 5, false], [21, 26, true]] })]);
const burbuja = fila(1).querySelector(".cb-burbuja");
out.burbuja = { liga: burbuja.querySelectorAll("a").length, menciones: burbuja.querySelectorAll(".chat-mencion").length, img: burbuja.querySelectorAll("img").length,
  texto: burbuja.querySelector(".cb-texto").textContent };
return out;
""")
    externa = [p for p in out["externa"] if isinstance(p, dict)]
    assert externa == [{"texto": "https://ejemplo.com/a?b=1&c=2", "href": "https://ejemplo.com/a?b=1&c=2", "target": "_blank", "rel": "noopener noreferrer"}]
    assert out["externa"][-1] == "."   # the full stop of the sentence is not part of the link
    assert [p["href"] for p in out["pelada"] if isinstance(p, dict)] == ["https://ejemplo.com/"]
    propias = [p for p in out["propia"] if isinstance(p, dict)]
    assert [p["href"] for p in propias] == ["/aprende", "#viaje"] and all(p["target"] is None for p in propias)   # our own site opens in the app
    assert [p["texto"] for p in out["parentesis"] if isinstance(p, dict)] == ["ejemplo.com"] and out["parentesis"][-1] == ")"
    for caso in ("correo", "palabra", "javascript", "otroEsquema"):
        assert all(isinstance(p, str) for p in out[caso]), caso
    assert [p["href"] for p in out["comillas"] if isinstance(p, dict)] == ["https://ejemplo.com/"]
    assert "<img" in "".join(p for p in out["comillas"] if isinstance(p, str))
    assert out["burbuja"]["liga"] == 1 and out["burbuja"]["menciones"] == 2 and out["burbuja"]["img"] == 0
    assert "onerror" in out["burbuja"]["texto"]   # it is text, not markup


def test_names_in_their_colour_corner_tail_big_emojis_and_the_edited_mark(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
poner([mensaje(1), mensaje(2), mensaje(3, { yo: true, autor: { id: 1, nombre: "Ana" }, texto: "🔥🔥" }), mensaje(4, { texto: "🔥" }),
  mensaje(5, { texto: "🔥🔥🔥🔥" }), mensaje(6, { texto: "hola 🔥" }), mensaje(7, { texto: "🔥", respuesta: { id: 1, yo: false, autor: { id: 7, nombre: "Beto" },
  texto: "m1", foto: false, borrado: false } }), mensaje(8, { editado: true })]);
const clases = (id) => fila(id).className.split(" ");
out.cola = [1, 2, 3, 4, 5, 6, 7, 8].map((id) => clases(id).includes("cb-cola"));
out.nombreDentro = fila(1).querySelectorAll(".cb-burbuja > .cb-nombre").length;
out.nombreColor = fila(1).querySelector(".cb-nombre").className;
out.nombreSigue = fila(2).querySelectorAll(".cb-nombre").length;
out.caras = [1, 2].map((id) => fila(id).querySelectorAll(".cb-lado .avatar").length);
out.grande = [3, 4, 5, 6, 7].map((id) => fila(id).querySelector(".cb-burbuja").classList.contains("cb-grande"));
out.hora = fila(8).querySelector(".cb-hora").textContent;
out.aria = fila(1).querySelector(".cb-burbuja").getAttribute("aria-label");
out.rol = fila(1).querySelector(".cb-burbuja").getAttribute("role");
return out;
""")
    assert out["cola"] == [False, True, True, False, False, False, False, True]   # last of each run: 2, 3 (mine), 8 (4 to 7 run on with the same author)
    assert out["nombreDentro"] == 1 and "av-1" in out["nombreColor"] and out["nombreSigue"] == 0
    assert out["caras"] == [0, 1]   # the face goes with the last bubble of the run, the name with the first
    assert out["grande"] == [True, True, False, False, False]
    assert out["hora"].startswith("editado · ")
    assert out["aria"] == "Beto: m1. Enter abre las opciones" and out["rol"] == "group"


def _tokens(tema):
    css = (SITE / "tokens.css").read_text(encoding="utf-8")
    bloque = css[css.index(":root {"):] if tema == "dark" else css[css.index(':root[data-theme="light"] {'):]
    bloque = bloque[:bloque.index("\n}")]
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;", bloque))


def _luz(hex_color):
    canales = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lineal = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def _contraste(a, b):
    claro, oscuro = sorted((_luz(a), _luz(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def _mezcla(color, tinta, parte):
    return "#" + "".join(f"{round(int(color[i:i + 2], 16) * parte + int(tinta[i:i + 2], 16) * (1 - parte)):02x}" for i in (1, 3, 5))


def test_name_colours_read_at_4_5_to_1_on_the_bubble_and_the_page_in_both_themes():
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    regla = re.search(r"\.cb-nombre \{[^}]*color: color-mix\(in srgb, var\(--av-c, var\(--muted\)\) (\d+)%, var\(--ink\)\)", css)
    assert regla, "the name colour rule changed: update this test"
    parte = int(regla.group(1)) / 100
    for tema in ("dark", "light"):
        t = _tokens(tema)
        for color in ("z1", "z2", "z3", "z4", "z5", "cat-4"):
            nombre = _mezcla(t[color], t["ink"], parte)
            for fondo in ("surface", "page"):
                assert _contraste(nombre, t[fondo]) >= 4.5, (tema, color, fondo)


def test_unread_line_stays_where_the_person_left_off_and_the_round_arrow_counts_new_messages(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
out.puro = [
  chatInicioNoLeidos([mensaje(1), mensaje(2), mensaje(3, { yo: true }), mensaje(4)], 1, 0),
  chatInicioNoLeidos([mensaje(1), mensaje(2), mensaje(3)], null, 2),
  chatInicioNoLeidos([mensaje(1), mensaje(2, { yo: true })], 2, 0),
  chatInicioNoLeidos([mensaje(1), { id: 2, tipo: "auto", texto: "x", creado: "2026-01-01T00:00:00" }], null, 0),
];
out.alAbrir = chatS.raya;   // the scene: Beto wrote two messages Ana has not read
out.lineas = document.querySelectorAll("#grupo-chat .cb-raya").length;
poner([mensaje(1), mensaje(2), mensaje(3)]);
chatS.raya = { id: 2, n: 2 };
chatPintar(chatS);
const nodos = [...document.querySelectorAll("#grupo-chat .chat-items > *")];
const linea = nodos.findIndex((n) => n.classList.contains("cb-raya"));
out.linea = { texto: nodos[linea].textContent, antesDe: nodos[linea + 1].dataset.id, aria: nodos[linea].getAttribute("aria-label") };
servidor.push(mensaje(4));
await chatPreguntar(chatS);
out.siguePuesta = document.querySelectorAll("#grupo-chat .cb-raya").length;
chatS.raya = { id: 3, n: 1 };
chatPintar(chatS);
out.unoSolo = document.querySelector("#grupo-chat .cb-raya").textContent;
chatEnviarNuevo(chatS, "hola", null, null, null);   // answering is reading: the line goes
out.trasResponder = document.querySelectorAll("#grupo-chat .cb-raya").length;
// the round arrow
const flecha = document.querySelector("#grupo-chat .chat-flecha");
out.flecha = { rol: flecha.tagName, oculta: flecha.hidden, aria: flecha.getAttribute("aria-label") };
Object.defineProperty(chatS.lista, "scrollHeight", { configurable: true, value: 5000 });   // the list is not at the bottom
servidor.push(mensaje(60), mensaje(61), mensaje(62, { yo: true }));
await chatPreguntar(chatS);
out.lejos = { oculta: flecha.hidden, n: document.querySelector("#grupo-chat .chat-flecha-n").textContent,
  aria: flecha.getAttribute("aria-label"), nuevos: chatS.nuevosN };
flecha.click();
out.alTocar = { n: chatS.nuevosN, cuenta: document.querySelector("#grupo-chat .chat-flecha-n").hidden, visible: !flecha.hidden };
return out;
""")
    assert out["puro"] == [{"id": 2, "n": 2}, {"id": 2, "n": 2}, None, None]
    assert out["alAbrir"] and out["alAbrir"]["n"] >= 1 and out["lineas"] == 1
    assert out["linea"] == {"texto": "2 mensajes no leídos", "antesDe": "2", "aria": "2 mensajes no leídos"}
    assert out["siguePuesta"] == 1 and out["unoSolo"] == "1 mensaje no leído"
    assert out["trasResponder"] == 0
    assert out["flecha"]["rol"] == "BUTTON" and out["flecha"]["aria"] == "Bajar al último mensaje"
    assert out["lejos"] == {"oculta": False, "n": "2", "aria": "Bajar al último mensaje. 2 mensajes nuevos", "nuevos": 2}
    assert out["alTocar"] == {"n": 0, "cuenta": True, "visible": False}   # at the bottom the arrow goes away


def test_the_draft_is_kept_per_group_and_account_cleared_on_send_and_not_shown_to_another_account(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const campo = document.querySelector("#grupo-chat textarea");
const clave = `chatBorrador:${chatS.yo}:${chatS.id}`;
campo.value = "a medias";
campo.toca("input");
out.guardado = JSON.parse(localStorage.getItem(clave));
out.clave = clave;
// another account on the same phone: the draft of the first one is not read
const yoAntes = chatS.yo;
chatS.yo = 999;
out.otraCuenta = chatBorradorLeer(chatS);
chatS.yo = yoAntes;
out.mismaCuenta = chatBorradorLeer(chatS);
// a new chat of the same account and group starts with it
chatS.caja.poner("", {});
const draft = chatBorradorLeer(chatS);
chatS.caja.poner(draft.texto, draft.mapa);
out.vuelve = campo.value;
escribeYa("#grupo-chat", "a medias");
out.trasEnviar = localStorage.getItem(clave);
// editing is not a draft
chatEditar(chatS, mensaje(2, { yo: true, texto: "otro", editable_hasta: futuro() }));
campo.value = "texto de la edición";
campo.toca("input");
out.edicion = localStorage.getItem(clave);
return out;
""")
    assert out["guardado"]["t"] == "a medias" and re.fullmatch(r"chatBorrador:\d+:\d+", out["clave"])
    assert out["otraCuenta"] is None and out["mismaCuenta"]["texto"] == "a medias" and out["vuelve"] == "a medias"
    assert out["trasEnviar"] is None and out["edicion"] is None


def test_the_draft_goes_with_the_session():
    base = (SITE / "base.js").read_text(encoding="utf-8")
    olvidar = (SITE / "actualizar.js").read_text(encoding="utf-8")
    assert 'startsWith("chatBorrador:")' in base and 'startsWith("chatBorrador:")' in olvidar


def test_the_poll_sends_the_clock_of_the_previous_answer_and_replaces_changed_messages_without_repainting_for_nothing(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const citado = mensaje(2, { texto: "viejo" });
poner([mensaje(1), citado, mensaje(3, { tipo: "auto", texto: "Beto corrió 5 km" }),
  mensaje(4, { respuesta: { id: 2, yo: false, autor: { id: 7, nombre: "Beto" }, texto: "viejo", foto: false, borrado: false } })]);
chatS.reloj = null;
await chatPreguntar(chatS);
relojServidor = "2026-12-27T21:00:00";
await chatPreguntar(chatS);
await chatPreguntar(chatS);
const polls = llamadas.filter((u) => /despues=/.test(u));
out.primera = /cambios=/.test(polls[0]);
out.segunda = polls[1].includes(`cambios=${encodeURIComponent("2026-12-27T20:00:00")}`);
out.tercera = polls[2].includes(`cambios=${encodeURIComponent("2026-12-27T21:00:00")}`);
// nothing changed: the same copies come back and the list is not repainted
let pintados = 0;
const pintar = chatPintar;
globalThis.chatPintar = (...a) => { pintados += 1; return pintar(...a); };
pollCambios.push(JSON.parse(JSON.stringify(chatS.msgs[1])), JSON.parse(JSON.stringify(chatS.msgs[0])));
await chatPreguntar(chatS);
out.sinCambios = pintados;
// edited, with the quote that points to it
pollCambios.push({ ...citado, texto: "corregido", editado: true });
await chatPreguntar(chatS);
out.editado = { repintado: pintados, texto: fila(2).querySelector(".cb-texto").textContent, hora: fila(2).querySelector(".cb-hora").textContent,
  cita: fila(4).querySelector(".cb-cita-t").textContent };
// deleted
pollCambios.push({ ...citado, texto: null, autor: null, borrado: true, reacciones: [] });
await chatPreguntar(chatS);
out.borrado = { cita: fila(4).querySelector(".cb-cita-t").textContent, burbuja: fila(2).querySelector(".cb-borrado").textContent };
// a notice that was deleted goes away
pollCambios.push({ id: 3, tipo: "auto", borrado: true });
await chatPreguntar(chatS);
out.aviso = chatS.msgs.some((m) => m.id === 3);
// reactions of an old message
pollCambios.push({ ...chatS.msgs[0], reacciones: [{ emoji: "🔥", n: 1, mia: false, quien: [{ id: 8, nombre: "Cora", foto: null, yo: false }] }] });
await chatPreguntar(chatS);
out.reaccion = fila(1).querySelectorAll(".reac").length;
globalThis.chatPintar = pintar;
return out;
""")
    assert out["segunda"] and out["tercera"]
    assert out["sinCambios"] == 0
    assert out["editado"]["repintado"] == 1 and out["editado"]["texto"] == "corregido" and out["editado"]["hora"].startswith("editado")
    assert out["editado"]["cita"] == "corregido"
    assert out["borrado"] == {"cita": "Mensaje borrado", "burbuja": "Mensaje borrado"}
    assert out["aviso"] is False and out["reaccion"] == 1


def test_tapping_a_quote_goes_to_the_original_loading_older_pages_and_says_so_when_it_cannot_be_found(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
const cita = (id) => ({ id, yo: false, autor: { id: 7, nombre: "Beto" }, texto: `m${id}`, foto: false, borrado: false });
poner([mensaje(100), mensaje(101, { respuesta: cita(5) }), mensaje(102, { respuesta: { id: 4, oculto: true } }),
  mensaje(103, { respuesta: { id: 3, yo: false, autor: null, texto: "", foto: false, borrado: true } }),
  mensaje(104, { respuesta: { ...cita(2), texto: "la foto", foto: true } })]);
chatS.hayAnteriores = true;
const saltos = [];
chatS.lista.scrollTo = (o) => { saltos.push(o); };
const citas = (id) => fila(id).querySelector(".cb-cita");
out.textos = [101, 102, 103, 104].map((id) => citas(id).textContent);
out.botones = [101, 102, 103, 104].map((id) => citas(id).tagName);
// already loaded: no request
poner([mensaje(100), mensaje(101, { respuesta: cita(100) })]);
chatS.lista.scrollTo = (o) => { saltos.push(o); };
citas(101).click();
await asentar(6);
out.cargada = { pidio: llamadas.filter((u) => /antes=/.test(u)).length, resalta: fila(100).classList.contains("cb-resalta"), saltos: saltos.length };
// older: two pages, then it is there
poner([mensaje(100), mensaje(101, { respuesta: cita(5) })]);
chatS.hayAnteriores = true;
chatS.lista.scrollTo = (o) => { saltos.push(o); };
paginas.push({ mensajes: [mensaje(98), mensaje(99)], anteriores: true }, { mensajes: [mensaje(4), mensaje(5), mensaje(97)], anteriores: false });
citas(101).click();
await asentar(12);
out.paginas = llamadas.filter((u) => /antes=/.test(u)).map((u) => u.replace(/^.*\\?/, ""));
out.llego = { fila: !!fila(5), resalta: !!fila(5) && fila(5).classList.contains("cb-resalta"), saltos: saltos.length };
// it cannot be found: said in the box's one-line slot
poner([mensaje(100), mensaje(101, { respuesta: cita(5) })]);
chatS.hayAnteriores = true;
paginas.push({ mensajes: [mensaje(99)], anteriores: false });
citas(101).click();
await asentar(12);
out.noEsta = document.querySelector("#grupo-chat .cc-error").textContent;
// at most 20 pages
poner([mensaje(100), mensaje(101, { respuesta: cita(5) })]);
chatS.hayAnteriores = true;
const antes = llamadas.filter((u) => /antes=/.test(u)).length;
for (let i = 0; i < 30; i++) paginas.push({ mensajes: [mensaje(99 - i)], anteriores: true });
citas(101).click();
await asentar(40);
out.maximo = llamadas.filter((u) => /antes=/.test(u)).length - antes;
return out;
""")
    assert out["textos"] == ["Beto" + "m5", "Mensaje no disponible", "Mensaje borrado", "Beto📷 la foto"]
    assert out["botones"] == ["BUTTON", "DIV", "BUTTON", "BUTTON"]   # a hidden quote has nothing to go to
    assert out["cargada"] == {"pidio": 0, "resalta": True, "saltos": 1}
    assert out["paginas"] == ["antes=100&hasta=5", "antes=98&hasta=5"]   # the oldest loaded each time, down to the one asked for
    assert out["llego"]["fila"] and out["llego"]["resalta"] and out["llego"]["saltos"] >= 1
    assert out["noEsta"] == "No encontramos ese mensaje."
    assert out["maximo"] == 20


def test_the_small_chat_shows_the_quote_on_one_line_and_has_no_reply_edit_or_pin(web_ctx):
    out = _pantalla(web_ctx, """
const out = {};
await asentar(20);
const lista = grupoCache.lista;
const ultimos = lista[0].chat.ultimos;
const base = ultimos[ultimos.length - 1];
lista[0].chat.ultimos = [...ultimos, { ...base, id: base.id + 1, yo: false, texto: "con cita", reacciones: [], puede_borrar: false,
  respuesta: { id: base.id, yo: false, autor: { id: 7, nombre: "Beto" }, texto: base.texto || "x", foto: false, borrado: false } }];
document.querySelector(".sn-viaje .chat-chico").llenar();
await asentar(4);
const nodo = document.querySelector(".sn-viaje .chat-chico .chc-lista .cb[data-id=\\"" + (base.id + 1) + "\\"]");
out.hay = !!nodo;
out.cita = nodo && nodo.querySelector(".cb-cita") && nodo.querySelector(".cb-cita").className;
out.flecha = nodo && nodo.querySelectorAll(".cb-resp").length;
const cuerpo = nodo.querySelector(".cb-burbuja");
nodo.toca("pointerdown", { pointerType: "touch", pointerId: 1, button: 0, clientX: 100, clientY: 300, target: cuerpo });
await asentar(10);
out.opciones = [...document.querySelectorAll("dialog.cbm .cbm-op")].map((b) => b.textContent);
const dialogo = document.querySelector("dialog.cbm");
if (dialogo) dialogo.toca("keydown", { key: "Escape" });
nodo.toca("pointerdown", { pointerType: "touch", pointerId: 1, button: 0, clientX: 100, clientY: 300 });
nodo.toca("pointermove", { pointerType: "touch", pointerId: 1, button: 0, clientX: 190, clientY: 300 });
nodo.toca("pointerup", { pointerType: "touch", pointerId: 1, button: 0, clientX: 190, clientY: 300 });
out.respondiendo = !!document.querySelector(".sn-viaje .chat-chico .cc-arriba:not([hidden])");
return out;
""", ruta=lambda m: "#viaje")
    assert out["hay"] and "linea" in out["cita"] and out["flecha"] == 0
    assert "Responder" not in out["opciones"] and "Editar" not in out["opciones"] and not any("arriba" in o.lower() for o in out["opciones"])
    assert "Copiar" in out["opciones"] and out["respondiendo"] is False


def test_styles_for_the_new_pieces_use_tokens_respect_reduced_motion_and_fit_a_small_screen():
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    flotante = css[css.index("dialog.cbm {"):css.index(".cb-quienes")]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", flotante) and "rgb(" not in flotante   # colours only from tokens
    assert "max-height: calc(100% - 2 * var(--space-12))" in flotante and "min(290px, calc(100% - 2 * var(--space-12)))" in flotante
    assert "min-height: 44px" in flotante
    assert "touch-action: pan-y" in css and ".cb-resalta .cb-burbuja { animation: none;" in css
    assert "overflow-x: hidden" in (SITE / "styles.css").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_the_new_pieces_do_not_use_innerhtml_or_libraries():
    for nombre in ("componentes_chat_mensaje.js", "vista_chat_acciones.js"):
        fuente = (SITE / nombre).read_text(encoding="utf-8")
        assert "innerHTML" not in fuente and "insertAdjacentHTML" not in fuente and "eval(" not in fuente, nombre
        subprocess.run(["node", "--check", str(SITE / nombre)], check=True)
