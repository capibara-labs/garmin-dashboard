"""Chat like WhatsApp, phase 3 (screen): «is typing…», several photos together (the album), the pinned bar and search. Runs the whole site
in node (dom_sitio.js) on top of the fake network of test_chat_pantalla_whatsapp.py."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_chat_pantalla_whatsapp import EXTRA, _pantalla  # noqa: F401  (EXTRA is the fake network of phase 2)

SITE = Path(__file__).resolve().parent.parent / "site"
ROOT = SITE.parent

# On top of phase 2's network: every poll is counted (`sondeos`) and answers with `escribiendo` and `fijado`; a poll can be held
# (`retener`); searches wait in `busquedas` until the test answers them.
FASE3 = r"""
const sondeos = [];
const busquedas = [];
let escribiendoServidor = [];
let fijadoServidor = null;
let retener = null;
const antesDeFase3 = globalThis.fetch;
globalThis.fetch = (url, opciones = {}) => {
  const metodo = (opciones.method || "GET").toUpperCase();
  const texto = String(url);
  if (metodo === "GET" && /\/chat\?despues=/.test(texto)) {
    sondeos.push(texto);
    const responder = () => sobre({ mensajes: servidor.splice(0), cambios: pollCambios.splice(0), reloj: relojServidor,
      fijado: fijadoServidor, escribiendo: escribiendoServidor, anteriores: false });
    return retener ? retener.then(responder) : responder();
  }
  if (metodo === "GET" && /\/chat\/buscar\?q=/.test(texto)) {
    return new Promise((ok) => busquedas.push({ q: decodeURIComponent(texto.split("q=")[1]), ok: (resultados) => ok(sobre({ resultados })) }));
  }
  return antesDeFase3(url, opciones);
};
const foto = (id) => ({ url: `/f/${id}.jpg`, ancho: 4, alto: 3 });
const alb = (id, extra = {}) => mensaje(id, { texto: null, foto: foto(id), album: "alb-12345678", ...extra });
const campoCaja = () => document.querySelector("#grupo-chat textarea");
const teclea = (texto) => {
  const campo = campoCaja();
  campo.value = texto;
  campo.toca("input");
};
const subtitulo = () => document.querySelector("#grupo-chat .chat-sub");
const elegirFotos = async (cuantas) => {
  const archivo = document.querySelector("#grupo-chat .cc-archivo");
  archivo.files = Array.from({ length: cuantas }, (_, i) => new Blob([`foto${i}`]));
  archivo.toca("change");
  await asentar(12);
  return archivo;
};
const casillas = (id) => fila(id).querySelectorAll(".cb-alb-foto");
const visor = () => document.querySelector(".vf");
const botonVisor = (nombre) => [...document.querySelectorAll(".vf button")].find((b) => b.getAttribute("aria-label") === nombre);
"""


def _fase3(web_ctx, guion, ruta=lambda m: f"#juntos/{m.gid}/chat"):
    return _pantalla(web_ctx, FASE3 + guion, ruta=ruta)


# ---------------------------------------------------------------- typing

def test_typing_sends_one_extra_poll_on_the_first_letter_and_never_one_request_per_key(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1)]);
await asentar(20);
chatS.escribioEn = 0;
sondeos.length = 0;
// four keys in a row: exactly ONE extra poll, and it carries the mark
["h", "ho", "hol", "hola"].forEach(teclea);
await asentar(10);
out.cuatroTeclas = sondeos.length;
out.primeraConMarca = /escribiendo=1/.test(sondeos[0]);
// the normal poll while the person keeps typing carries the mark too (no extra request)
teclea("hola q");
await chatPreguntar(chatS);
out.sondeoNormal = { n: sondeos.length, marca: /escribiendo=1/.test(sondeos[1]) };
// an emptied box stops it: no request on that key, and the next poll has no mark
teclea("");
const antesVacio = sondeos.length;
await asentar(4);
out.vacio = { pidio: sondeos.length - antesVacio, escribioEn: chatS.escribioEn };
await chatPreguntar(chatS);
out.trasVacio = /escribiendo=1/.test(sondeos.at(-1));
// idle (the last key was long ago): the next first letter asks once more
chatS.escribioEn = Date.now() - 6000;
const antesQuieto = sondeos.length;
teclea("x");
await asentar(10);
out.quieto = { pidio: sondeos.length - antesQuieto, marca: /escribiendo=1/.test(sondeos.at(-1)) };
// idle: the poll stops carrying the mark once the last key is older than a few seconds
chatS.escribioEn = Date.now() - 6000;
await chatPreguntar(chatS);
out.pasoElTiempo = /escribiendo=1/.test(sondeos.at(-1));
// editing a message is not typing: no request, no mark
chatS.escribioEn = 0;
chatS.editando = { id: 1 };
const antesEdicion = sondeos.length;
teclea("editando");
await asentar(6);
const pidioLaTecla = sondeos.length - antesEdicion;
await chatPreguntar(chatS);
out.edicion = { pidio: pidioLaTecla, marca: /escribiendo=1/.test(sondeos.at(-1)), escribioEn: chatS.escribioEn };
chatS.editando = null;
// restoring a draft is not typing either (the box is filled without a key)
chatS.escribioEn = 0;
const antesBorrador = sondeos.length;
chatS.caja.poner("un borrador", {});
await asentar(6);
out.borrador = { pidio: sondeos.length - antesBorrador, escribioEn: chatS.escribioEn };
return out;
""")
    assert out["cuatroTeclas"] == 1 and out["primeraConMarca"]
    assert out["sondeoNormal"] == {"n": 2, "marca": True}
    assert out["vacio"] == {"pidio": 0, "escribioEn": 0} and out["trasVacio"] is False
    assert out["quieto"] == {"pidio": 1, "marca": True} and out["pasoElTiempo"] is False
    assert out["edicion"] == {"pidio": 0, "marca": False, "escribioEn": 0}
    assert out["borrador"] == {"pidio": 0, "escribioEn": 0}


def test_typing_mark_stops_on_sending_and_a_poll_in_flight_never_gets_a_parallel_one(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1)]);
await asentar(20);
chatS.escribioEn = 0;
sondeos.length = 0;
teclea("hola");
await asentar(8);
out.antesDeEnviar = { n: sondeos.length, escribioEn: chatS.escribioEn > 0 };
campoCaja().value = "hola";
document.querySelector("#grupo-chat form").toca("submit");
await asentar(6);
out.alEnviar = chatS.escribioEn;
// after sending, the first letter is «idle» again: one extra poll
sondeos.length = 0;
teclea("o");
await asentar(8);
out.trasEnviar = sondeos.length;
// a poll in flight (without the mark): the first letter does not start a second one in parallel; one follows right after it
chatS.escribioEn = 0;
await asentar(8);
sondeos.length = 0;
let liberar = null;
retener = new Promise((ok) => { liberar = ok; });
const enVuelo = chatPreguntar(chatS);
await asentar(2);
teclea("a");
teclea("ab");
await asentar(6);
out.enVuelo = sondeos.length;
retener = null;
liberar();
await enVuelo;
await asentar(12);
out.trasVuelo = { n: sondeos.length, marca: /escribiendo=1/.test(sondeos.at(-1)) };
return out;
""")
    assert out["antesDeEnviar"] == {"n": 1, "escribioEn": True}
    assert out["alEnviar"] == 0 and out["trasEnviar"] == 1
    assert out["enVuelo"] == 1   # only the one already out
    assert out["trasVuelo"] == {"n": 2, "marca": True}


def test_the_subtitle_says_who_is_typing_in_a_slot_of_fixed_height(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1)]);
chatS.miembros = [{ id: 2, nombre: "Dani", foto: null }, { id: 3, nombre: "Luis", foto: null }];
chatSubtituloPintar(chatS);
await asentar(20);
out.nadie = subtitulo().textContent;
const lugar = subtitulo().parent;
escribiendoServidor = ["Dani"];
await chatPreguntar(chatS);
out.uno = { texto: subtitulo().textContent, clase: subtitulo().classList.contains("escribe") };
escribiendoServidor = ["Dani", "Luis"];
await chatPreguntar(chatS);
out.dos = subtitulo().textContent;
escribiendoServidor = ["Dani", "Luis", "Ana"];
await chatPreguntar(chatS);
out.varias = subtitulo().textContent;
escribiendoServidor = [];
await chatPreguntar(chatS);
out.fin = { texto: subtitulo().textContent, clase: subtitulo().classList.contains("escribe") };
out.mismoNodo = subtitulo().parent === lugar && document.querySelectorAll("#grupo-chat .chat-sub").length === 1;
return out;
""")
    assert out["nadie"] == "Dani, Luis y tú"
    assert out["uno"] == {"texto": "Dani está escribiendo…", "clase": True}
    assert out["dos"] == "Dani y Luis están escribiendo…" and out["varias"] == "Varias personas están escribiendo…"
    assert out["fin"] == {"texto": "Dani, Luis y tú", "clase": False} and out["mismoNodo"]


# ---------------------------------------------------------------- album

def test_choosing_several_photos_shows_previews_with_a_way_to_remove_each_and_the_native_input_is_multiple(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
const archivo = document.querySelector("#grupo-chat .cc-archivo");
out.multiple = "multiple" in archivo.attrs;
out.accept = archivo.getAttribute("accept");
await elegirFotos(3);
const previa = () => document.querySelector("#grupo-chat .cc-previa");
out.tres = { visible: !previa().hidden, miniaturas: previa().querySelectorAll(".cc-mini-quita").length };
out.etiquetas = [...previa().querySelectorAll(".cc-mini-quita")].map((b) => b.getAttribute("aria-label"));
previa().querySelectorAll(".cc-mini-quita")[1].click();
out.dos = previa().querySelectorAll(".cc-mini-quita").length;
// more than 10 in one go: only 10 stay and the box says so
await elegirFotos(12);
out.tope = { miniaturas: previa().querySelectorAll(".cc-mini-quita").length, aviso: document.querySelector("#grupo-chat .cc-error").textContent };
// one photo: the old preview with its single ✕
while (previa().querySelectorAll(".cc-mini-quita").length) previa().querySelector(".cc-mini-quita").click();
previa().querySelector(".cc-quitar").click();
await elegirFotos(1);
out.una = { quitar: previa().querySelectorAll(".cc-quitar").length, miniaturas: previa().querySelectorAll(".cc-mini-quita").length };
out.enviarActivo = !document.querySelector("#grupo-chat .cc-enviar").disabled;
return out;
""")
    assert out["multiple"] and "image/jpeg" in out["accept"]
    assert out["tres"] == {"visible": True, "miniaturas": 3}
    assert out["etiquetas"] == ["Quitar la foto 1", "Quitar la foto 2", "Quitar la foto 3"]
    assert out["dos"] == 2
    assert out["tope"]["miniaturas"] == 10 and out["tope"]["aviso"] == "Se pueden mandar hasta 10 fotos juntas."
    assert out["una"] == {"quitar": 1, "miniaturas": 0} and out["enviarActivo"]


def test_several_photos_go_as_messages_of_one_album_in_order_with_the_caption_on_the_first_and_retry_per_photo(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1)]);
await asentar(10);
await elegirFotos(3);
escribeYa("#grupo-chat", "mira esto");
await asentar(8);
out.enCamino = { grids: document.querySelectorAll("#grupo-chat .cb-album").length, casillas: document.querySelectorAll("#grupo-chat .cb-alb-foto").length,
  pendientes: chatS.pend.length, posts: cola.length };
const primero = cola[0].campos;
out.primero = { texto: primero.texto, album: /^[A-Za-z0-9-]{8,36}$/.test(primero.album), foto: primero.foto !== undefined };
const album = primero.album;
confirma(cola.shift(), { texto: "mira esto", foto: foto(11), album });
await asentar(10);
out.segundo = { posts: cola.length, texto: cola[0].campos.texto, mismoAlbum: cola[0].campos.album === album, foto: cola[0].campos.foto !== undefined };
// the second one fails: only its tile says so, with its own retry; the third waits behind it and still goes
cola.shift().no(new Error("sin red"));
await asentar(12);
out.fallo = { acciones: [...document.querySelectorAll("#grupo-chat .cb-alb-accion")].map((b) => b.textContent),
  tercero: cola.length, grids: document.querySelectorAll("#grupo-chat .cb-album").length };
confirma(cola.shift(), { texto: null, foto: foto(13), album });
await asentar(10);
document.querySelector("#grupo-chat .cb-alb-accion").click();
await asentar(10);
out.reintento = { posts: cola.length, album: cola[0].campos.album === album, texto: cola[0].campos.texto, foto: cola[0].campos.foto !== undefined };
confirma(cola.shift(), { texto: null, foto: foto(12), album });
await asentar(14);
out.final = { grids: document.querySelectorAll("#grupo-chat .cb-album").length, casillas: document.querySelectorAll("#grupo-chat .cb-alb-foto").length,
  pendientes: chatS.pend.length, acciones: document.querySelectorAll("#grupo-chat .cb-alb-accion").length };
return out;
""")
    assert out["enCamino"] == {"grids": 1, "casillas": 3, "pendientes": 3, "posts": 1}   # one grid at once, one POST at a time
    assert out["primero"] == {"texto": "mira esto", "album": True, "foto": True}
    assert out["segundo"] == {"posts": 1, "texto": "", "mismoAlbum": True, "foto": True}
    assert out["fallo"]["acciones"] == ["Reintentar"] and out["fallo"]["tercero"] == 1 and out["fallo"]["grids"] == 1
    assert out["reintento"] == {"posts": 1, "album": True, "texto": "", "foto": True}
    assert out["final"] == {"grids": 1, "casillas": 3, "pendientes": 0, "acciones": 0}


def test_a_photo_that_cannot_be_retried_says_why_and_is_taken_out_with_its_own_button(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1)]);
await elegirFotos(2);
await asentar(4);
document.querySelector("#grupo-chat form").toca("submit");
await asentar(8);
const [a, b] = chatS.pend;
a.estado = "fallo";
a.sinReintento = true;
a.motivo = "Ya mandaste 30 fotos hoy. Mañana puedes mandar más.";
chatRepintarPend(chatS);
out.pintado = { acciones: [...document.querySelectorAll("#grupo-chat .cb-alb-accion")].map((x) => x.textContent),
  motivo: (document.querySelector("#grupo-chat .cb-album").closest(".cb").querySelector(".cb-motivo") || { textContent: "" }).textContent };
document.querySelector("#grupo-chat .cb-alb-accion").click();
await asentar(4);
out.trasQuitar = { pendientes: chatS.pend.length, esLaOtra: chatS.pend[0] === b };
return out;
""")
    assert out["pintado"] == {"acciones": ["Quitar"], "motivo": "Ya mandaste 30 fotos hoy. Mañana puedes mandar más."}
    assert out["trasQuitar"] == {"pendientes": 1, "esLaOtra": True}


def test_an_album_is_one_grid_of_two_columns_four_at_most_with_the_rest_as_plus_n(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
const tamano = (n, desde) => Array.from({ length: n }, (_, i) => alb(desde + i));
poner([mensaje(1), ...tamano(2, 10), mensaje(20), ...tamano(3, 30), mensaje(40), ...tamano(7, 50), mensaje(60), alb(70, { album: "otro-12345678" })]);
out.rejillas = document.querySelectorAll("#grupo-chat .cb-album").length;
out.dos = { casillas: casillas(10).length, clase: fila(10).querySelector(".cb-album").className };
out.tres = { casillas: casillas(30).length, clase: fila(30).querySelector(".cb-album").className };
out.siete = { casillas: casillas(50).length, mas: fila(50).querySelector(".cb-alb-mas").textContent,
  enLaUltima: casillas(50)[3].querySelectorAll(".cb-alb-mas").length };
// a single photo of an album (the others are gone) is an ordinary photo
out.sola = { rejilla: fila(70).querySelectorAll(".cb-album").length, foto: fila(70).querySelectorAll(".cb-foto").length };
// the row carries the id of the first message and every id it holds
out.ids = { fila: fila(10).dataset.id, todos: fila(10).dataset.albumids, aria: fila(10).querySelector(".cb-album").getAttribute("aria-label") };
out.etiquetaCasilla = casillas(10)[1].querySelector(".cb-alb-abre").getAttribute("aria-label");
return out;
""")
    assert out["rejillas"] == 3
    assert out["dos"]["casillas"] == 2 and out["dos"]["clase"] == "cb-album"
    assert out["tres"]["casillas"] == 3 and "tres" in out["tres"]["clase"]
    assert out["siete"] == {"casillas": 4, "mas": "+3", "enLaUltima": 1}
    assert out["sola"] == {"rejilla": 0, "foto": 1}
    assert out["ids"]["fila"] == "10" and out["ids"]["todos"] == "10 11" and out["ids"]["aria"] == "2 fotos de Beto"
    assert out["etiquetaCasilla"] == "Foto 2 de 2: Beto"


def test_an_album_cut_by_paging_with_deleted_or_hidden_photos_or_interrupted_still_paints_right(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
const grids = () => document.querySelectorAll("#grupo-chat .cb-album").length;
const borrado = (id) => mensaje(id, { texto: null, autor: null, borrado: true, reacciones: [] });
// a deleted photo in the middle leaves no hole and no «Mensaje borrado» line
poner([alb(1), alb(2), borrado(3), alb(4)]);
out.borradoAdentro = { grids: grids(), casillas: casillas(1).length, lineasBorradas: document.querySelectorAll("#grupo-chat .cb-borrado").length };
// deleted at the end: it is its own line
poner([alb(1), alb(2), borrado(3)]);
out.borradoAlFinal = { casillas: casillas(1).length, lineasBorradas: document.querySelectorAll("#grupo-chat .cb-borrado").length };
// the first photo was deleted: the next one is now the first of the grid
poner([borrado(1), alb(2), alb(3), alb(4)]);
out.sinPrimera = { casillas: casillas(2).length, ids: fila(2).dataset.albumids };
// the page cut the album: what is loaded paints as a grid; only one left is a normal photo
poner([alb(8), alb(9)]);
out.cortadoPorPagina = { casillas: casillas(8).length };
poner([alb(9)]);
out.unaSola = { grids: grids(), fotos: document.querySelectorAll("#grupo-chat .cb-foto").length };
// another person's message in between: two pieces, nothing breaks
poner([alb(1), alb(2), mensaje(3), alb(4), alb(5)]);
out.interrumpido = { grids: grids(), uno: casillas(1).length, dos: casillas(4).length };
// two people with the same album key never mix
poner([alb(1), alb(2, { autor: { id: 8, nombre: "Cora", foto: null } })]);
out.dosAutores = { grids: grids() };
// an album key on a message without a photo is nothing special
poner([mensaje(1, { album: "alb-12345678" }), mensaje(2, { album: "alb-12345678" })]);
out.sinFoto = { grids: grids() };
return out;
""")
    assert out["borradoAdentro"] == {"grids": 1, "casillas": 3, "lineasBorradas": 0}
    assert out["borradoAlFinal"] == {"casillas": 2, "lineasBorradas": 1}
    assert out["sinPrimera"] == {"casillas": 3, "ids": "2 3 4"}
    assert out["cortadoPorPagina"] == {"casillas": 2}
    assert out["unaSola"] == {"grids": 0, "fotos": 1}
    assert out["interrumpido"] == {"grids": 2, "uno": 2, "dos": 2}
    assert out["dosAutores"] == {"grids": 0} and out["sinFoto"] == {"grids": 0}


def test_a_tap_on_an_album_opens_the_viewer_on_that_photo_and_one_can_move_among_them(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([alb(1), alb(2), alb(3), alb(4), alb(5), alb(6)]);
casillas(1)[2].querySelector(".cb-alb-abre").click();
out.abre = { hay: !!visor(), foto: visor().querySelector(".vf-img").getAttribute("src"), cuenta: visor().querySelector(".vf-cuenta").textContent };
botonVisor("Foto siguiente").click();
out.siguiente = { foto: visor().querySelector(".vf-img").getAttribute("src"), cuenta: visor().querySelector(".vf-cuenta").textContent };
botonVisor("Foto siguiente").click();
botonVisor("Foto siguiente").click();
out.alFinal = { cuenta: visor().querySelector(".vf-cuenta").textContent, sigue: botonVisor("Foto siguiente").disabled };
document.toca("keydown", { key: "ArrowLeft" });
out.flechaTecla = visor().querySelector(".vf-cuenta").textContent;
visor().toca("pointerdown", { clientX: 100 });
visor().toca("pointerup", { clientX: 260 });
out.deslizar = visor().querySelector(".vf-cuenta").textContent;
visor().toca("click", { target: visor() });   // the tap that ends a swipe does not close it
out.sigueAbierto = !!visor();
botonVisor("Cerrar la foto").click();
out.cerrado = !visor();
// the «+N» tile opens on the fourth photo
casillas(1)[3].querySelector(".cb-alb-abre").click();
out.masN = visor().querySelector(".vf-cuenta").textContent;
document.toca("keydown", { key: "Escape" });
out.escape = !visor();
// a plain photo still opens alone, with no arrows
poner([mensaje(1, { foto: foto(1), texto: "" })]);
fila(1).querySelector(".cb-foto").click();
out.sola = { hay: !!visor(), flechas: document.querySelectorAll(".vf-nav").length, cuenta: document.querySelectorAll(".vf-cuenta").length };
document.toca("keydown", { key: "Escape" });
return out;
""")
    assert out["abre"] == {"hay": True, "foto": "/f/3.jpg", "cuenta": "3 de 6"}
    assert out["siguiente"] == {"foto": "/f/4.jpg", "cuenta": "4 de 6"}
    assert out["alFinal"] == {"cuenta": "6 de 6", "sigue": True}
    assert out["flechaTecla"] == "5 de 6" and out["deslizar"] == "4 de 6"
    assert out["sigueAbierto"] and out["cerrado"] and out["masN"] == "4 de 6" and out["escape"]
    assert out["sola"] == {"hay": True, "flechas": 0, "cuenta": 0}


def test_the_bubble_of_an_album_acts_on_its_first_message_and_the_viewer_menu_on_that_photo(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([alb(1, { texto: "las del domingo" }), alb(2, { puede_borrar: true }), alb(3)]);
// menu of the bubble: the first message
fila(1).querySelector(".cb-mas").click();
out.opciones = opcionesMenu();
respuestas.push({ ...chatS.msgs[0], reacciones: [{ emoji: "👍", n: 1, mia: true, quien: [{ id: 1, nombre: "Ana", foto: null, yo: true }] }] });
document.querySelector("dialog.cbm .cbm-reacs button").click();
await asentar(4);
out.reaccion = enviados.at(-1).url.replace(/^.*\\/chat\\//, "");
// reply: the quote is of the first message
chatResponder(chatS, chatS.msgs[0]);
out.cita = barra().textContent;
chatCancelarBarra(chatS);
// a quote or a search that points to the second photo finds the row of the album
let centrado = 0;
chatS.lista.scrollTo = () => { centrado += 1; };
await chatIrA(chatS, 3);
out.irAOtraFoto = { centrado, resalta: fila(1).classList.contains("cb-resalta") };
// in the viewer, the menu is about the photo that is on screen
casillas(1)[1].querySelector(".cb-alb-abre").click();
botonVisor("Opciones de esta foto").click();
out.visorCerrado = !visor();
out.menuFoto = opcionesMenu();
const dialogo = menuAbierto();
dialogo.toca("keydown", { key: "Escape" });
dialogo.close();
return out;
""")
    assert "Responder" in out["opciones"] and "Copiar" in out["opciones"]
    assert out["reaccion"].startswith("1/reaccion")
    assert "las del domingo" in out["cita"] and "Beto" in out["cita"]
    assert out["irAOtraFoto"] == {"centrado": 1, "resalta": True}
    assert out["visorCerrado"] and len(out["menuFoto"]) == 2 and "Borrar" in out["menuFoto"][0] and "Reportar" in out["menuFoto"][1]


def test_the_small_chat_paints_an_album_as_one_grid(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
await asentar(20);
const lista = grupoCache.lista;
const ultimos = lista[0].chat.ultimos;
const base = ultimos[ultimos.length - 1].id;
const unaFoto = (id) => ({ id, tipo: "persona", yo: false, texto: null, borrado: false, creado: new Date().toISOString(), album: "pe-12345678",
  foto: { url: `/f/${id}.jpg`, ancho: 4, alto: 3 }, autor: { id: 7, nombre: "Beto", foto: null }, reacciones: [], puede_borrar: false });
lista[0].chat.ultimos = [...ultimos, unaFoto(base + 1), unaFoto(base + 2), unaFoto(base + 3)];
document.querySelector(".sn-viaje .chat-chico").llenar();
await asentar(4);
const chica = document.querySelector(`.sn-viaje .chat-chico .chc-lista .cb[data-id="${base + 1}"]`);
out.hay = !!chica;
out.casillas = chica && chica.querySelectorAll(".cb-alb-foto").length;
out.otras = document.querySelectorAll(`.sn-viaje .chat-chico .chc-lista .cb[data-id="${base + 2}"]`).length;
out.filaConFoto = chica && chica.parent.classList.contains("chc-foto");
chica.querySelector(".cb-alb-abre").click();
out.visor = !!document.querySelector(".vf") && document.querySelector(".vf-cuenta").textContent;
document.toca("keydown", { key: "Escape" });
return out;
""", ruta=lambda m: "#viaje")
    assert out["hay"] and out["casillas"] == 3 and out["otras"] == 0 and out["filaConFoto"]
    assert out["visor"] == "1 de 3"


# ---------------------------------------------------------------- pinned bar

def test_the_pinned_bar_appears_and_leaves_by_poll_goes_to_the_message_and_can_be_unpinned_without_moving_the_list(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1), mensaje(2, { texto: "Salimos el domingo a las 6" }), mensaje(3)]);
await asentar(20);
const barraFijado = () => document.querySelector("#grupo-chat .chat-fijado");
out.sinFijar = barraFijado().hidden;
// the viewport shrinks by the bar's height when it shows: the list is moved the same distance
const lista = chatS.lista;
Object.defineProperty(lista, "clientHeight", { configurable: true, get: () => (chatS.fijadoBarra.hidden ? 600 : 556) });
lista.scrollTop = 300;
fijadoServidor = { id: 2, yo: false, autor: { id: 7, nombre: "Beto" }, texto: "Salimos el domingo a las 6", foto: false };
await chatPreguntar(chatS);
out.aparece = { oculta: barraFijado().hidden, texto: document.querySelector(".chat-fijado-texto").textContent, scroll: lista.scrollTop };
out.aria = document.querySelector(".chat-fijado-ir").getAttribute("aria-label");
// the same pin on the next poll touches nothing
lista.scrollTop = 310;
await chatPreguntar(chatS);
out.igual = lista.scrollTop;
// it was edited: the text follows
fijadoServidor = { ...fijadoServidor, texto: "Salimos a las 7" };
await chatPreguntar(chatS);
out.editado = document.querySelector(".chat-fijado-texto").textContent;
// tap: goes to the message (flash on its row)
let saltos = 0;
lista.scrollTo = () => { saltos += 1; };
document.querySelector(".chat-fijado-ir").click();
await asentar(6);
out.ir = { saltos, resalta: fila(2).classList.contains("cb-resalta") };
// unpin from the bar: POST fijar=0, the bar leaves with the answer
respuestas.push({ fijado: null });
lista.scrollTop = 400;
document.querySelector(".chat-fijado-quita").click();
await asentar(8);
out.quita = { post: enviados.at(-1).url.replace(/^.*\\/chat\\//, ""), campos: enviados.at(-1).campos.fijar, oculta: barraFijado().hidden, scroll: lista.scrollTop };
// somebody else pins one and the next poll shows it; then somebody removes it and the poll hides it
fijadoServidor = { id: 3, yo: false, autor: { id: 7, nombre: "Beto" }, texto: "m3", foto: false };
await chatPreguntar(chatS);
out.otraVez = !barraFijado().hidden;
fijadoServidor = null;
await chatPreguntar(chatS);
out.seFue = barraFijado().hidden;
// a photo pin and a pin of my own
fijadoServidor = { id: 2, yo: true, autor: { id: 1, nombre: "Ana" }, texto: "", foto: true };
await chatPreguntar(chatS);
out.foto = document.querySelector(".chat-fijado-texto").textContent;
return out;
""")
    assert out["sinFijar"] is True
    assert out["aparece"] == {"oculta": False, "texto": "Beto: Salimos el domingo a las 6", "scroll": 344}
    assert out["aria"] == "Mensaje fijado: Beto: Salimos el domingo a las 6. Toca para ir a él"
    assert out["igual"] == 310 and out["editado"] == "Beto: Salimos a las 7"
    assert out["ir"]["saltos"] >= 1 and out["ir"]["resalta"]
    assert out["quita"] == {"post": "2/fijar", "campos": "0", "oculta": True, "scroll": 356}
    assert out["otraVez"] and out["seFue"] and out["foto"] == "Tú: 📷 Foto"


# ---------------------------------------------------------------- search

def test_search_opens_in_the_bar_asks_after_a_wait_drops_late_answers_marks_words_and_jumps(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1, { texto: "Hola a todos" }), mensaje(2, { texto: "Nos vemos en la CANCIÓN del domingo" }),
  mensaje(3, { texto: "hola, hola" }), mensaje(4, { texto: "otra cosa" })]);
await asentar(20);
const buscador = () => document.querySelector("#grupo-chat .chat-buscador");
const campo = () => document.querySelector("#grupo-chat .chat-busca-campo");
const cuenta = () => document.querySelector("#grupo-chat .chat-busca-cuenta").textContent;
const marcas = () => [...document.querySelectorAll("#grupo-chat .chat-items mark")].map((m) => m.textContent);
const buscaTeclea = (texto) => { campo().value = texto; campo().toca("input"); };
out.cerrado = { buscador: buscador().hidden, sub: !document.querySelector("#grupo-chat .chat-quien").hidden };
document.querySelector("#grupo-chat .chat-lupa").click();
out.abierto = { buscador: !buscador().hidden, sub: document.querySelector("#grupo-chat .chat-quien").hidden, lupa: document.querySelector("#grupo-chat .chat-lupa").hidden };
// one letter asks nothing
buscaTeclea("h");
await asentar(8);
out.unaLetra = busquedas.length;
// typing fast asks once, after the wait
buscaTeclea("ho");
buscaTeclea("hol");
await asentar(8);
out.rapido = { pedidas: busquedas.length, q: busquedas[0].q };
// the text changed while that answer was on its way: the first answer is stale and is dropped
buscaTeclea("hola");
await asentar(8);
out.dosPedidas = busquedas.map((b) => b.q);
busquedas[0].ok([{ id: 4, creado: "x" }]);
await asentar(8);
out.tardia = { cuenta: cuenta(), i: chatS.busca.i, ids: chatS.busca.ids.length };
// the words are marked at once, without accents or case mattering
out.marcasAlTeclear = marcas();
let saltos = 0;
chatS.lista.scrollTo = () => { saltos += 1; };
busquedas[1].ok([{ id: 3, creado: "x" }, { id: 1, creado: "x" }]);
await asentar(10);
out.respuesta = { cuenta: cuenta(), saltos, resalta: fila(3).classList.contains("cb-resalta"), marcas: marcas(),
  actual: [...fila(3).querySelectorAll("mark.actual")].length, ant: document.querySelector("#grupo-chat .chat-ant").disabled,
  sig: document.querySelector("#grupo-chat .chat-sig").disabled };
// previous = older result; next = newer
document.querySelector("#grupo-chat .chat-ant").click();
await asentar(6);
out.alAnterior = { cuenta: cuenta(), resalta: fila(1).classList.contains("cb-resalta"), actualEn1: fila(1).querySelectorAll("mark.actual").length,
  ant: document.querySelector("#grupo-chat .chat-ant").disabled, sig: document.querySelector("#grupo-chat .chat-sig").disabled };
document.querySelector("#grupo-chat .chat-sig").click();
await asentar(6);
out.alSiguiente = cuenta();
// accents are ignored the way the server does: «cancion» marks «CANCIÓN»
buscaTeclea("cancion");
await asentar(8);
out.acentos = marcas();
busquedas.at(-1).ok([{ id: 2, creado: "x" }]);
await asentar(8);
// new messages keep coming while it is open, with their words marked
buscaTeclea("hola");
await asentar(8);
busquedas.at(-1).ok([{ id: 3, creado: "x" }]);
await asentar(8);
servidor.push(mensaje(5, { texto: "Hola de nuevo" }));
await chatPreguntar(chatS);
out.nuevo = { esta: !!fila(5), marcas: [...fila(5).querySelectorAll("mark")].map((m) => m.textContent) };
// nothing found
buscaTeclea("zzz");
await asentar(8);
busquedas.at(-1).ok([]);
await asentar(8);
out.nada = { cuenta: cuenta(), ant: document.querySelector("#grupo-chat .chat-ant").disabled, sig: document.querySelector("#grupo-chat .chat-sig").disabled };
// closing leaves the chat as it was: marks gone, the box and the line under the title back, polling goes on
buscaTeclea("hola");
await asentar(8);
document.querySelector("#grupo-chat .chat-cierra").click();
await asentar(4);
out.cierra = { marcas: marcas().length, buscador: buscador().hidden, sub: !document.querySelector("#grupo-chat .chat-quien").hidden,
  lupa: !document.querySelector("#grupo-chat .chat-lupa").hidden, busca: chatS.busca, textos: document.querySelectorAll("#grupo-chat .cb-texto").length };
servidor.push(mensaje(6, { texto: "hola otra vez" }));
await chatPreguntar(chatS);
out.sigue = { esta: !!fila(6), marcas: fila(6).querySelectorAll("mark").length };
// an answer that arrives after closing is dropped (no marks, no jump)
document.querySelector("#grupo-chat .chat-lupa").click();
buscaTeclea("hola");
await asentar(8);
const tarde = busquedas.at(-1);
document.querySelector("#grupo-chat .chat-cierra").click();
tarde.ok([{ id: 1, creado: "x" }]);
await asentar(8);
out.tarde = { busca: chatS.busca, marcas: marcas().length };
return out;
""")
    assert out["cerrado"] == {"buscador": True, "sub": True}
    assert out["abierto"] == {"buscador": True, "sub": True, "lupa": True}
    assert out["unaLetra"] == 0
    assert out["rapido"] == {"pedidas": 1, "q": "hol"}
    assert out["dosPedidas"] == ["hol", "hola"]
    assert out["tardia"] == {"cuenta": "", "i": -1, "ids": 0}   # the stale answer changed nothing
    assert out["marcasAlTeclear"] == ["Hola", "hola", "hola"]
    assert out["respuesta"]["cuenta"] == "1 de 2" and out["respuesta"]["saltos"] >= 1 and out["respuesta"]["resalta"]
    assert out["respuesta"]["marcas"] == ["Hola", "hola", "hola"] and out["respuesta"]["actual"] == 2
    assert out["respuesta"]["ant"] is False and out["respuesta"]["sig"] is True
    assert out["alAnterior"] == {"cuenta": "2 de 2", "resalta": True, "actualEn1": 1, "ant": True, "sig": False}
    assert out["alSiguiente"] == "1 de 2"
    assert out["acentos"] == ["CANCIÓN"]
    assert out["nuevo"] == {"esta": True, "marcas": ["Hola"]}
    assert out["nada"] == {"cuenta": "Sin resultados", "ant": True, "sig": True}
    assert out["cierra"] == {"marcas": 0, "buscador": True, "sub": True, "lupa": True, "busca": None, "textos": out["cierra"]["textos"]}
    assert out["cierra"]["textos"] >= 4
    assert out["sigue"] == {"esta": True, "marcas": 0}
    assert out["tarde"] == {"busca": None, "marcas": 0}


def test_search_marks_with_nodes_around_links_and_mentions_and_hostile_text_stays_text(web_ctx):
    out = _fase3(web_ctx, """
const out = {};
poner([mensaje(1, { texto: "<b>hola</b> en https://ejemplo.com/hola", menciones: [] }),
  mensaje(2, { texto: "@Hola Pedro, hola", menciones: [[0, 5, false]] })]);
await asentar(10);
document.querySelector("#grupo-chat .chat-lupa").click();
const campo = document.querySelector("#grupo-chat .chat-busca-campo");
campo.value = "hola";
campo.toca("input");
await asentar(4);
const items = document.querySelector("#grupo-chat .chat-items");
out.marcas = [...items.querySelectorAll("mark")].map((m) => m.textContent);
out.textos = [fila(1).querySelector(".cb-texto").textContent, fila(2).querySelector(".cb-texto").textContent];
out.sinEtiquetaCreada = items.querySelectorAll("b").length;
out.enLiga = [...items.querySelectorAll("a mark")].length;
out.enMencion = [...items.querySelectorAll(".chat-mencion mark")].length;
return out;
""")
    assert out["marcas"] == ["hola", "hola", "Hola", "hola"]
    assert out["textos"] == ["<b>hola</b> en https://ejemplo.com/hola", "@Hola Pedro, hola"]   # the text is unchanged
    assert out["sinEtiquetaCreada"] == 0 and out["enLiga"] == 1 and out["enMencion"] == 1


# ---------------------------------------------------------------- the rest

def test_the_bar_keeps_its_height_whatever_it_shows_and_the_new_styles_use_only_tokens():
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    bloque = css[css.index("Chat like WhatsApp, phase 3"):]
    assert re.search(r"\.chat-barra \{[^}]*height: 44px", bloque) and re.search(r"\.chat-fijado \{[^}]*height: 44px", bloque)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", bloque.replace("rgba(", "", 0)) or "rgba(" not in bloque
    assert "aspect-ratio: 1" in bloque and "font-weight" not in bloque   # the tiles keep their place; choosing changes no weight


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_the_new_code_builds_with_nodes_only_and_its_texts_exist_in_both_languages():
    for nombre in ("vista_chat_mas.js", "componentes_chat.js"):
        fuente = (SITE / nombre).read_text(encoding="utf-8")
        assert "innerHTML" not in fuente and "insertAdjacentHTML" not in fuente and "eval(" not in fuente, nombre
        subprocess.run(["node", "--check", str(SITE / nombre)], check=True)
    usadas = set(re.findall(r'T\("(sitio\.chat\.[\w]+)"', (SITE / "vista_chat_mas.js").read_text(encoding="utf-8")))
    usadas |= set(re.findall(r'T\("(sitio\.chat\.[\w]+)"', (SITE / "componentes_chat.js").read_text(encoding="utf-8")))
    for idioma in ("es", "en"):
        textos = json.loads((SITE / "i18n" / f"{idioma}.json").read_text(encoding="utf-8"))
        assert not [clave for clave in usadas if clave not in textos], (idioma, usadas - set(textos))
    assert (ROOT / "diseno" / "iconos" / "buscar.svg").exists() and (ROOT / "diseno" / "iconos" / "fijar.svg").exists()


def test_no_array_method_on_a_nodelist():
    """A browser's NodeList has no `find`, `map`, `filter`... but the fake DOM of these tests returns arrays, so only this catches it
    (it broke going to a quoted message that was not loaded yet)."""
    malo = re.compile(r"querySelectorAll\((?:[^()]|\([^()]*\))*\)\.(?:find|map|filter|some|every|reduce|slice|includes|at)\b")
    sitio = Path(__file__).resolve().parents[1] / "site"
    assert [f"{f.name}: {m.group(0)}" for f in sorted(sitio.glob("*.js")) for m in malo.finditer(f.read_text())] == []


def test_the_photo_viewer_owns_the_sideways_swipe():
    """Without `touch-action` the browser takes the finger and `pointerup` never comes: the next photo would not show."""
    css = (Path(__file__).resolve().parents[1] / "site" / "componentes.css").read_text()
    assert re.search(r"\.vf \{[^}]*touch-action: pinch-zoom", css)
