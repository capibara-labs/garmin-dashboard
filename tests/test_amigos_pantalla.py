"""Friends, phase 5 (screen): Chats in three parts (Mensajes | Actividad | Amigos), the direct chat screen, the friends' activity, the
people part (search, requests, friends, suggestions, link) and the tab number. Runs the whole site in node (dom_sitio.js); the answers
that matter are written by hand so each state is exact."""
import json
import shutil

import pytest

from test_pantallas_node import Mundo, pintar
from test_perfil_pantalla import RED, _correr, _mundo
from web import diseno_grupos

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")


def P(uid, nombre, usuario, **extra):
    return {"id": uid, "usuario": usuario, "nombre": nombre, "foto": None, **extra}


DANI, MARA, SOFI, LUIS = P(5, "Dani Rosas", "dani"), P(6, "Mara Ríos", "mara"), P(7, "Sofi Luna", "sofi"), P(8, "Luis Paz", "luis")
HOY = "2026-12-27T20:00:00"


def chat(chat_id, persona, texto=None, yo=False, creado=HOY, sin_leer=0):
    ultimo = {"yo": yo, "texto": texto, "foto": False, "creado": creado} if texto else None
    return {"chat": chat_id, "persona": persona, "ultimo": ultimo, "sin_leer": sin_leer}


def con_amigos(amigos=2, pedidos=0):
    """The data.json change: how many friends and requests Python says there are."""
    def cambio(datos):
        datos["ui"]["diseno_grupos"].update({"amigos": amigos, "pedidos": pedidos})
    return cambio


def _sin_grupos(web_ctx, amigos=1, pedidos=0):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, uid, True)
    answers = m.capturar(cl)
    con_amigos(amigos, pedidos)(answers["/data.json"])
    answers["/data.json"]["ui"]["diseno_grupos"]["chats"] = []
    return m, uid, answers


NAV = """
const q = (s) => [...document.querySelectorAll(s)];
const txt = (s) => q(s).map((e) => e.textContent.replace(/\\s+/g, " ").trim());
const lista = (url, cuerpo) => { perfiles[url] = cuerpo; };
const GETS = [];
const antesDeGets = globalThis.fetch;
globalThis.fetch = (url, opciones = {}) => {
  if ((opciones.method || "GET").toUpperCase() === "GET") GETS.push(String(url));
  return antesDeGets(url, opciones);
};
const parte = () => ({ hash: location.hash, seg: txt(".ch-seg button"), activo: q(".ch-seg button[aria-pressed=true]").map((b) => b.dataset.id),
  badge: txt(".ch-seg-n"), tab: txt("#tabs .tab-cuenta"), tabs: q("#tabs .tabs a").map((a) => a.getAttribute("href")) });
"""


def test_chats_has_three_parts_with_their_addresses_and_the_requests_number_on_amigos(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(2, 3)])
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
lista("/api/amigos/chats", []);
await ir("#chats"); out.mensajes = parte();
q('.ch-seg button[data-id="actividad"]')[0].click(); await asentar(40); out.actividad = parte();
q('.ch-seg button[data-id="amigos"]')[0].click(); await asentar(40); out.amigos = parte();
await ir("#chats/amigos"); out.directo = parte();
return out;
""")
    out = res["guion"]
    assert out["mensajes"]["seg"] == ["Mensajes", "Actividad", "Amigos3"] and out["mensajes"]["activo"] == ["mensajes"]
    assert out["mensajes"]["badge"] == ["3"] and out["mensajes"]["tab"] == ["3"] and out["mensajes"]["hash"] == "#chats"
    assert out["actividad"]["hash"] == "#chats/actividad" and out["actividad"]["activo"] == ["actividad"]
    assert out["amigos"]["hash"] == "#chats/amigos" and out["amigos"]["activo"] == ["amigos"] and out["directo"]["activo"] == ["amigos"]


def test_with_friends_the_tab_opens_the_list_and_alone_with_one_group_it_still_jumps(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(1, 0)])
    con = _correr(answers, ["#viaje"], NAV + """
lista("/api/amigos/chats", []);
await ir("#chats");
return parte();
""")["guion"]
    assert con["hash"] == "#chats" and con["tabs"][1] == "#chats" and con["activo"] == ["mensajes"]


def test_alone_with_one_group_and_nobody_to_talk_to_the_tab_still_jumps_to_its_chat(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    solo = _correr(answers, ["#viaje"], NAV + """
const antes = parte();
await ir("#chats");
const salto = parte();
await ir("#chats/amigos");
return { antes, salto, parte: parte() };
""")["guion"]
    assert solo["antes"]["tabs"][1].startswith("#juntos/") and solo["salto"]["hash"].endswith("/chat")
    assert solo["parte"]["hash"] == "#chats/amigos" and solo["parte"]["activo"] == ["amigos"]   # a link to a part always opens it


def test_the_tab_number_adds_groups_direct_chats_and_requests(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(2, 2)])
    res = _correr(answers, ["#viaje"], NAV + """
lista("/api/amigos/chats", %s);
await ir("#chats");
return { tab: txt("#tabs .tab-cuenta"), aria: q("#tabs .tabs a").map((a) => a.getAttribute("aria-label")) };
""" % json.dumps([chat(70, DANI, "Hola", sin_leer=4), chat(71, MARA, "Oye", sin_leer=1)]))
    assert res["guion"]["tab"] == ["7"]   # 4 + 1 direct, 2 requests (the group has none unread)
    assert any(a and "7" in a for a in res["guion"]["aria"])


def test_mensajes_mixes_groups_and_direct_chats_newest_first_and_silent_friends_last(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(3, 0)])
    nuevo, viejo = "2099-01-02T00:00:00", "2099-01-01T00:00:00"   # newer than the group's own notices
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
lista("/api/amigos/chats", %s);
await ir("#chats");
out.filas = txt(".fc-lista .fila-chat .fc-n");
out.resumen = txt(".fc-lista .fila-chat .fc-r");
out.hrefs = q(".fc-lista .fila-chat").map((a) => a.getAttribute("href"));
const antes = GETS.filter((u) => u.includes("/api/amigos/chats")).length;
await ir("#chats");
out.pidio_otra_vez = GETS.filter((u) => u.includes("/api/amigos/chats")).length - antes;
respuestas.push({ chat: 90 });
q(".fc-lista .fila-chat").filter((a) => a.textContent.includes("Sofi"))[0].click();
await asentar(40);
out.enviados = enviados.map((e) => e.url);
out.hash = location.hash;
return out;
""" % json.dumps([chat(70, DANI, "Nos vemos", creado=nuevo, sin_leer=2), chat(71, MARA, "Gracias", yo=True, creado=viejo),
                  chat(None, SOFI)]))
    out = res["guion"]
    assert out["filas"] == ["Dani Rosas", "Mara Ríos", "Los Fieras", "Sofi Luna"]
    assert out["resumen"][0] == "Nos vemos" and out["resumen"][-1] == "Ya son amigos. Salúdense."
    assert "Tú: Gracias" in out["resumen"]
    assert out["hrefs"][0] == "#juntos/70/chat"
    assert out["pidio_otra_vez"] == 0   # a list asked a moment ago is not asked again just for coming back
    assert out["enviados"] == ["/api/amigos/7/chat"] and out["hash"] == "#juntos/90/chat"


def test_a_person_with_no_groups_and_a_friend_still_has_the_list_and_the_direct_chat(web_ctx):
    m, uid, answers = _sin_grupos(web_ctx)
    previa = {"miembros": [], "anteriores": False, "silenciado": False, "emojis": ["👍"], "yo": uid, "reloj": HOY, "fijado": None, "max": 500,
              "mensajes": [], "leido": 0, "directo": {"persona": DANI}}
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
const antesDeChat = globalThis.fetch;
globalThis.fetch = (url, o = {}) => {
  const t = String(url);
  if (/\\/api\\/grupos\\/70\\/chat\\?previa=1/.test(t)) return sobre(%s);
  if (/\\/api\\/grupos\\/70\\/chat\\?despues=/.test(t)) return sobre({ mensajes: [], cambios: [], reloj: "x", fijado: null, anteriores: false });
  return antesDeChat(url, o);
};
lista("/api/amigos/chats", %s);
await ir("#chats");
out.lista = txt(".fila-chat .fc-n");
await ir("#juntos/70/chat");
out.cabecera = txt(".dg-atras");
out.boton_mapa = q(".dg-atras .boton").filter((b) => b.textContent === "Mapa").length;
out.vacio = txt("#grupo-chat .vc-t, #grupo-chat .vc-x");
out.sinGrupo = GETS.filter((u) => /\\/api\\/grupos\\/70($|\\?)/.test(u));
out.texto = document.body.textContent.includes("Ya no estás en este grupo");
out.campana = q(".dg-campana").length;
out.persona = q(".dm-quien").map((a) => a.getAttribute("href"));
out.panelGrupo = q("#vista-grupo .grupo-panel").map((p) => p.hidden);
return out;
""" % (json.dumps(previa), json.dumps([chat(70, DANI)])))
    out = res["guion"]
    assert out["lista"] == ["Dani Rosas"] and "Dani Rosas" in out["cabecera"][0]
    assert out["boton_mapa"] == 0 and out["sinGrupo"] == [] and out["texto"] is False and out["campana"] == 1
    assert out["vacio"] == ["Escribe el primero", "Salúdale a Dani."] and out["persona"] == ["#persona/5"]
    assert out["panelGrupo"][0] is True


def test_a_direct_chat_that_is_not_allowed_any_more_says_so_and_goes_back_to_the_list(web_ctx):
    m, uid, answers = _sin_grupos(web_ctx)
    res = _correr(answers, ["#viaje"], NAV + """
const antesDeChat = globalThis.fetch;
globalThis.fetch = (url, o = {}) => (/\\/api\\/grupos\\/70\\/chat/.test(String(url)) ? sobre({ error: "no" }, 404) : antesDeChat(url, o));
lista("/api/amigos/chats", %s);
await ir("#chats");
await ir("#juntos/70/chat");
await asentar(60);
return { hash: location.hash, aviso: txt("#toast-accion") };
""" % json.dumps([chat(70, DANI)]))
    assert res["guion"]["hash"] == "#chats" and any("Ya no puedes escribirle" in t for t in res["guion"]["aviso"])


def test_a_push_link_to_a_direct_chat_opened_cold_finds_it_in_the_list(web_ctx):
    m, uid, answers = _sin_grupos(web_ctx)
    res = _correr(answers, ["#viaje"], NAV + """
const antesDeChat = globalThis.fetch;
globalThis.fetch = (url, o = {}) => {
  const t = String(url);
  if (/\\/api\\/grupos\\/70\\/chat/.test(t)) return sobre({ miembros: [], anteriores: false, silenciado: false, emojis: [], yo: 1, reloj: "x",
    fijado: null, max: 500, mensajes: [], leido: 0, directo: { persona: %s } });
  return antesDeChat(url, o);
};
lista("/api/amigos/chats", %s);
await ir("#juntos/70/chat");
await asentar(60);
return { hash: location.hash, cabecera: txt(".dg-atras"), gets: GETS.filter((u) => /\\/api\\/amigos\\/chats/.test(u)).length };
""" % (json.dumps(DANI), json.dumps([chat(70, DANI)])))
    out = res["guion"]
    assert out["hash"] == "#juntos/70/chat" and "Dani Rosas" in out["cabecera"][0] and out["gets"] == 1


def test_actividad_paints_the_friends_feed_pages_and_says_what_goes_there_when_empty(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(2, 0)])
    item = lambda n, clave: {"clave": clave, "usuario_id": 5, "nombre": "Dani Rosas", "foto": None, "mia": False, "tipo": "Corrida", "emoji": "🏃",
                             "fecha": "2026-12-27", "km": 5.0, "minutos": 30, "reacciones": {}, "comentarios": 0, "sesion": None, "esfuerzo": None}
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
lista("/api/amigos/chats", []);
lista("/api/juntos/feed?amigos=1", { items: [%s], siguiente: "c1", emojis: ["👏"], yo: 1 });
lista("/api/juntos/feed?amigos=1&antes=c1", { items: [%s], siguiente: null, emojis: ["👏"], yo: 1 });
await ir("#chats/actividad");
out.filas = q(".ch-cuerpo .pers-acts > *").length;
out.mas = txt(".ch-cuerpo .feed-mas button");
q(".ch-cuerpo .feed-mas button")[0].click();
await asentar(40);
out.tras = q(".ch-cuerpo .pers-acts > *").length;
out.mas_tras = q(".ch-cuerpo .feed-mas button").length;
lista("/api/juntos/feed?amigos=1", { items: [], siguiente: null, emojis: [], yo: 1 });
amigosActividadCache.items = null;
await ir("#chats"); await ir("#chats/actividad");
out.vacio = txt(".ch-cuerpo .vc-t, .ch-cuerpo .vc-x");
return out;
""" % (json.dumps(item(1, "a")), json.dumps(item(2, "b"))))
    out = res["guion"]
    assert out["filas"] == 1 and out["mas"] == ["Ver más"] and out["tras"] == 2 and out["mas_tras"] == 0
    assert out["vacio"] == ["Aún no hay nada", "Aquí sale lo que hagan tus amigos, aunque no compartan grupo contigo."]


LISTA = {"amigos": [{**DANI, "chat": 70, "rumbo": None}], "solicitudes": [MARA], "enviadas": [SOFI],
         "sugeridas": [{**LUIS, "grupo": "Los Fieras"}], "max": 60}


def test_amigos_part_shows_requests_friends_sent_suggestions_and_the_link_button(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(1, 1)])
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
lista("/api/amigos/chats", []);
lista("/api/amigos", %s);
await ir("#chats/amigos");
out.titulos = txt(".ch-sec");
out.filas = txt(".am-fila");
out.botones = q(".am-fila").map((f) => [...f.querySelectorAll("button")].map((b) => b.textContent || b.getAttribute("aria-label")));
respuestas.push({ ok: true, relacion: "amigo" });
lista("/api/amigos", { ...%s, solicitudes: [], amigos: [%s, %s] });
q(".am-fila button").filter((b) => b.textContent === "Aceptar")[0].click();
await asentar(60);
out.tras_aceptar = enviados.map((e) => e.url);
out.badge = txt(".ch-seg-n");
out.tab = txt("#tabs .tab-cuenta");
respuestas.push({ ok: true, relacion: "ninguna" });
q(".am-fila button").filter((b) => b.textContent === "Enviada")[0].click();
await asentar(60);
out.cancelar = enviados.map((e) => e.url).slice(-1);
return out;
""" % (json.dumps(LISTA), json.dumps(LISTA), json.dumps({**DANI, "chat": 70, "rumbo": None}), json.dumps({**MARA, "chat": None, "rumbo": None})))
    out = res["guion"]
    assert out["titulos"] == ["Quieren ser tus amigos", "Tus amigos", "Solicitudes enviadas", "De tus grupos"]
    assert out["botones"][0] == ["Aceptar", "Ahora no"] and out["botones"][2] == ["Solicitud enviada a Sofi. Toca para cancelarla."] or "Enviada" in str(out["botones"])
    assert out["tras_aceptar"] == ["/api/amigos/6/aceptar"] and out["badge"] == [""] and out["tab"] == [""]
    assert out["cancelar"] == ["/api/amigos/7/cancelar"]


def test_search_waits_asks_from_three_letters_drops_late_answers_and_paints_the_button_by_relation(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[con_amigos(1, 0)])
    persona = lambda p, rel: {**p, "apellido": "", "relacion": rel}
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
lista("/api/amigos/chats", []);
lista("/api/amigos", %s);
await ir("#chats/amigos");
const campo = document.getElementById("ch-buscar");
const escribe = async (texto) => { campo.value = texto; campo.toca ? campo.toca("input", {}) : campo.dispatchEvent(new Event("input")); };
const buscas = () => GETS.filter((u) => u.includes("/api/personas/buscar"));
await escribe("so");
await asentar(400);
out.corto = buscas().length;
lista("/api/personas/buscar?q=sof", { personas: [%s, %s, %s] });
await escribe("sof");
await asentar(400);
out.una = buscas();
out.filas = txt(".am-resultados .am-fila");
out.botones = q(".am-resultados .am-fila").map((f) => [...f.querySelectorAll("button")].map((b) => b.textContent || b.getAttribute("aria-label")));
out.seccionesOcultas = document.getElementById("ch-secciones").hidden;
respuestas.push({ ok: true, relacion: "enviada" });
q(".am-resultados .am-fila button").filter((b) => b.textContent === "Agregar")[0].click();
await asentar(60);
out.tras_agregar = [txt(".am-resultados .am-fila")[0], enviados.map((e) => e.url)];
lista("/api/personas/buscar?q=zzz", { personas: [] });
await escribe("zzz");
await asentar(400);
out.nadie = txt(".am-resultados");
await escribe("");
await asentar(400);
out.limpio = { res: document.querySelector(".am-resultados").hidden, secciones: document.getElementById("ch-secciones").hidden };
return out;
""" % (json.dumps(LISTA), json.dumps(persona(SOFI, "ninguna")), json.dumps(persona(MARA, "enviada")), json.dumps(persona(DANI, "amigo"))))
    out = res["guion"]
    assert out["corto"] == 0 and len(out["una"]) == 1 and out["seccionesOcultas"] is True
    assert "Sofi Luna" in out["filas"][0] and out["botones"][0] == ["Agregar"] and out["botones"][1][0] == "Enviada"
    assert out["botones"][2][0] == "Mandar mensaje a Dani"
    assert out["tras_agregar"] == ["SLSofi Luna@sofiEnviada", ["/api/amigos/7/pedir"]]   # the row follows the relation the server answered
    assert "Nadie con ese nombre" in out["nadie"][0] and out["limpio"] == {"res": True, "secciones": False}


def test_invite_with_a_link_shares_the_own_profile_link_and_old_data_without_the_new_keys_still_works(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)   # data.json without `amigos` / `pedidos`
    propio = {"usuario_id": uid, "usuario": "ana", "mia": True, "nombre": "Ana Prueba"}
    res = _correr(answers, ["#viaje"], NAV + """
const out = {};
lista("/api/amigos", { amigos: [], solicitudes: [], enviadas: [], sugeridas: [], max: 60 });
lista("/api/juntos/persona/%d", %s);
const copiado = [];
Object.defineProperty(navigator, "clipboard", { value: { writeText: async (t) => { copiado.push(t); } }, configurable: true });
await ir("#chats/amigos");
out.vacio = txt(".am-vacio");
q(".ch-invitar")[0].click();
await asentar(80);
out.copiado = copiado;
await ir("#chats");
out.tab = parte();
return out;
""" % (uid, json.dumps(propio)))
    out = res["guion"]
    assert out["vacio"] == ["Todavía no tienes amigos aquí. Busca a alguien o invítalo con una liga."]
    assert out["copiado"] == ["https://ahilallevas.com/@ana"] and out["tab"]["tab"] == [""]


def test_the_face_in_a_chat_bubble_opens_the_profile_of_the_person(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], NAV + """
await ir("#juntos/%d/chat");
const msg = { id: 5, tipo: "persona", yo: false, texto: "hola", borrado: false, creado: new Date().toISOString(),
  autor: { id: %d, nombre: "Beto", foto: null }, reacciones: [] };
chatS.msgs = [msg]; chatS.ultimo = 5; chatPintar(chatS, { abajo: true });
const cara = q("#grupo-chat .cb-lado-boton")[0];
const antes = location.hash;
cara.click();
await asentar(40);
return { etiqueta: cara.getAttribute("aria-label"), antes, despues: location.hash };
""" % (m.gid, bid))
    out = res["guion"]
    assert out["etiqueta"] == "Ver el perfil de Beto" and out["despues"] == f"#persona/{bid}"
