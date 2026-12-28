"""Friends, phase 4 (screen): the Perfil tab (with and without Entreno, and where the apps' play button sits), the routes (#persona/<id>,
#persona/@usuario, #perfil, the old #juntos/persona/<id>), and the profile for each relation, limited, hidden parts, one's own and an old
answer without the new keys. Runs the whole site in node (dom_sitio.js); the profile answers are written by hand so each state is exact."""
import json
import shutil

import pytest

from test_pantallas_node import Mundo, pintar
from web import diseno_grupos

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

SELLO = {"id": "cancun", "nombre": "Cancún", "hecho": True, "fecha": "2026-10-01", "dibujo": "cancun", "nivel": 1, "tinta": "camino",
         "modo": "ida", "grupo": False, "numero": 1, "dorado": False}


def perfil(**extra):
    """What GET /api/juntos/persona/5 answers for a friend who shares everything (Dani); `extra` changes keys."""
    base = {"usuario_id": 5, "usuario": "dani", "nombre": "Dani Rosas", "mia": False, "pausa": False, "foto": None, "nivel": None,
            "grupos": [], "comparte": {"plan": True, "actividades": True}, "interruptores": {"plan": True, "actividades": True},
            "semana": {"minutos": 74, "objetivo": 90, "faltan": []}, "plan": None,
            "progreso": {"semanas": [{"inicio": "2026-11-02", "actual": False, "minutos": 30, "km": 4.0},
                                     {"inicio": "2026-11-23", "actual": True, "minutos": 74, "km": 8.0}], "periodos": [], "racha": 2, "carreras": []},
            "logros": None, "actividades": {"items": [], "siguiente": None, "hay_otras": False, "solo": "run"}, "emojis": ["👏"],
            "relacion": "amigo", "frase": "Voy por el 10.", "amigos_n": 12, "km_total": 214.0,
            "sellos": [SELLO] + [{**SELLO, "id": f"s{i}", "nombre": f"Lugar {i}"} for i in range(7)], "sellos_n": 8,
            "viaje": {"zona": "Países Bajos", "zona_id": "holanda", "rumbo": "Giethoorn", "km": 18.0, "de": 60.0, "grupo": None},
            "hechos": {"racha": 2, "mas_larga_km": 5.6, "mas_larga_tipo": "corrida", "carreras": 1,
                       "proxima": {"fecha": "2027-03-14", "distancia_km": 10.0}},
            "viste": [], "yo": 1}
    return {**base, **extra}


# The fake network on top of the page's: `perfiles` serves a profile by url (404 / 500 as numbers), POSTs are recorded in `enviados` and
# answered with what the test queued in `respuestas`.
RED = """
const enviados = [];
const respuestas = [];
const perfiles = {};
const pedidos = [];
const antesDeRed = globalThis.fetch;
const sobre = (cuerpo, estado = 200) => Promise.resolve({ ok: estado < 400, status: estado, headers: { get: () => "application/json" },
  json: async () => cuerpo });
globalThis.fetch = (url, opciones = {}) => {
  const metodo = (opciones.method || "GET").toUpperCase();
  const texto = String(url);
  if (metodo === "POST") {
    enviados.push({ url: texto, campos: Object.fromEntries(opciones.body) });
    return sobre(respuestas.shift() || { ok: true });
  }
  if (/\\/api\\/juntos\\/persona\\//.test(texto)) pedidos.push(texto);
  const servido = perfiles[texto];
  if (typeof servido === "number") return sobre({ error: "x" }, servido);
  if (servido) return sobre(servido);
  return antesDeRed(url, opciones);
};
const ir = async (hash) => {
  location.hash = hash;
  window.dispatchEvent(new Event("hashchange"));
  await asentar(40);
};
const raiz = () => document.getElementById("vista-persona");
const botones = () => [...raiz().querySelectorAll(".pf-acciones .boton")].map((b) => b.textContent);
const numeros = () => [...raiz().querySelectorAll(".pf-nums .pf-num")].map((n) => n.textContent);
const titulos = () => [...raiz().querySelectorAll(".card-t")].map((n) => n.textContent);
const toca = async (texto) => {
  const boton = [...document.querySelectorAll("button, a")].find((b) => b.textContent === texto);
  boton.click();
  await asentar(40);
  return !!boton;
};
"""


def _mundo(web_ctx, con_datos=True, diseno=True, datos=None):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=con_datos)
    bid, _ = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    if diseno:
        with web_ctx.sesiones() as db:
            diseno_grupos.poner(db, uid, True)
    answers = m.capturar(cl)
    for cambio in (datos or []):
        cambio(answers["/data.json"])
    return m, uid, bid, answers


def _correr(answers, rutas, guion=""):
    res = pintar(answers, rutas, guion=RED + guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    return res


def _perfiles(answers, **por_url):
    """Serves each profile before the site paints (the first route already asks for it)."""
    for url, cuerpo in por_url.items():
        answers[url] = cuerpo


def test_bottom_bar_has_perfil_last_with_and_without_entreno_and_the_play_button_gap(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    answers["/data.json"]["ui"]["app"] = True
    res = _correr(answers, ["#viaje", "#perfil"], """
window.AhiApp = { salir() {} };
pintarTabs();
const barra = () => [...document.querySelectorAll("#tabs [data-tab]")].map((a) => a.dataset.tab);
const flotante = () => document.getElementById("flotante-app").className.split(" ");
const con = { barra: barra(), flotante: flotante() };
datos.ui.entreno = false;
pintarTabs();
return { con, sin: { barra: barra(), flotante: flotante() } };
""")
    assert [p["barra"] for p in res["pantallas"]] == [["viajes", "chats", "entreno", "perfil"]] * 2
    con, sin = res["guion"]["con"], res["guion"]["sin"]
    assert con["barra"] == ["viajes", "chats", "entreno", "perfil"] and "en-quinta" in con["flotante"] and "en-cuarta" not in con["flotante"]
    assert sin["barra"] == ["viajes", "chats", "perfil"] and "en-cuarta" in sin["flotante"] and "en-quinta" not in sin["flotante"]


def test_perfil_tab_is_lit_on_your_own_profile_and_chats_on_somebody_elses(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    _perfiles(answers, **{f"/api/juntos/persona/{bid}": perfil(usuario_id=bid, id=bid)})
    res = _correr(answers, [f"#persona/{bid}", "#perfil"], """
const lit = () => document.querySelector('#tabs [aria-current="page"]').dataset.tab;
await ir("#perfil");
const own = lit();
await ir("#persona/%d");
return { own, other: lit() };
""" % bid)
    assert res["guion"] == {"own": "perfil", "other": "chats"}


def test_routes_by_id_by_username_own_and_the_old_one_keep_working(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    answers["__app"] = {"yo": uid}
    res = _correr(answers, ["#viaje"], """
const out = {};
perfiles["/api/juntos/persona/5"] = %s;
perfiles["/api/juntos/persona/@dani"] = %s;
await ir("#persona/5");
out.porId = { visible: !raiz().hidden, nombre: raiz().querySelector(".pf-nombre").textContent, usuario: raiz().querySelector(".pf-usuario").textContent };
await ir("#persona/@dani");
out.porUsuario = raiz().querySelector(".pf-nombre").textContent;
await ir("#juntos/persona/5");
out.vieja = location.hash;
await ir("#perfil");
out.propia = { hash: location.hash, titulo: raiz().querySelector(".pf-titulo").textContent };
await ir("#persona/@no%%20valido");
out.invalida = raiz().textContent.includes("No encontramos a esta persona");
out.pedidos = pedidos.filter((u, i, todos) => todos.indexOf(u) === i);
return out;
""" % (json.dumps(perfil()), json.dumps(perfil())))
    out = res["guion"]
    assert out["porId"] == {"visible": True, "nombre": "Dani Rosas", "usuario": "@dani"} and out["porUsuario"] == "Dani Rosas"
    assert out["vieja"] == "#persona/5" and out["invalida"] is True
    assert out["propia"] == {"hash": "#perfil", "titulo": "Tu perfil"}
    assert "/api/juntos/persona/@dani" in out["pedidos"] and f"/api/juntos/persona/{uid}" in out["pedidos"]


def test_back_goes_where_one_came_from_and_a_profile_to_a_profile_keeps_the_first_origin(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
perfiles["/api/juntos/persona/@dani"] = %s;
const atras = () => raiz().querySelector(".pf-bar a").getAttribute("href");
const out = {};
await ir("#hoy");
await ir("#persona/5");
out.deHoy = atras();
await ir("#persona/@dani");
out.entrePerfiles = atras();
await ir("#actividades");
await ir("#persona/5");
out.deActividades = atras();
return out;
""" % (json.dumps(perfil()), json.dumps(perfil())))
    assert res["guion"] == {"deHoy": "#hoy", "entrePerfiles": "#hoy", "deActividades": "#actividades"}


@pytest.mark.parametrize("relacion,botones", [
    ("amigo", ["Mensaje", "Son amigos ✓"]),
    ("pidio", ["Aceptar solicitud", "Ahora no"]),
    ("enviada", ["Solicitud enviada"]),
    ("ninguna", ["Agregar"]),
])
def test_buttons_follow_the_relation(web_ctx, relacion, botones):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
return botones();
""" % json.dumps(perfil(relacion=relacion)))
    assert res["guion"] == botones


def test_profile_shows_everything_in_the_order_of_the_sample(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
const hijos = [...raiz().querySelector(".pf").children].map((n) => n.className.split(" ")[0]);
const cuerpo = [...raiz().querySelector(".pf-cuerpo").children].map((n) => n.className.split(" ")[0]);
return { hijos, cuerpo, titulos: titulos(), numeros: numeros(), frase: raiz().querySelector(".pf-frase-txt").textContent,
  sellos: raiz().querySelectorAll(".pf-sello").length, verTodos: [...raiz().querySelectorAll(".pf-pie .boton")].map((b) => b.textContent),
  hechos: [...raiz().querySelectorAll(".pf-hechos p")].map((p) => p.textContent) };
""" % json.dumps(perfil()))
    out = res["guion"]
    assert out["hijos"] == ["pf-bar", "pf-escena", "pf-id", "pf-cuerpo"]
    assert out["cuerpo"] == ["card", "card", "card", "card", "juntos-feed"]
    assert out["titulos"][:4] == ["Viaje de ahora", "Pasaporte", "Esta semana", "Logros"] and "Actividades" in out["titulos"]
    assert out["numeros"] == ["214km recorridos", "8sellos", "12amigos"] and out["frase"] == "Voy por el 10."
    assert out["sellos"] == 6 and out["verTodos"] == ["Ver todos"]   # the first six; «Ver todos» only when there are more
    assert out["hechos"] == ["Racha2 semanas seguidas", "Corrida más larga5.6 km", "Carreras1 terminada", "Próxima carrera10 km, domingo 14 mar"]


def test_ver_todos_of_somebody_else_opens_in_place_and_closes(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
const cuenta = () => raiz().querySelectorAll(".pf-sello").length;
const antes = cuenta();
await toca("Ver todos");
const abierto = cuenta();
await toca("Ver menos");
return { antes, abierto, cerrado: cuenta() };
""" % json.dumps(perfil()))
    assert res["guion"] == {"antes": 6, "abierto": 8, "cerrado": 6}


def test_units_miles_and_english(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx, datos=[lambda d: d["ui"].update({"distancia": "mi"})])
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
return { numeros: numeros(), viaje: raiz().querySelector(".pf-viaje").textContent };
""" % json.dumps(perfil()))
    assert res["guion"]["numeros"][0] == "133millas recorridas"
    assert "11.2 de 37.3 mi" in res["guion"]["viaje"]


def test_the_trip_card_writes_the_km_like_viajes_with_one_decimal_and_the_rest_to_go(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
return { viaje: raiz().querySelector(".pf-viaje").textContent, faltan: raiz().querySelector(".pers-faltan").textContent };
""" % json.dumps(perfil(viaje={"zona": "Yucatán", "zona_id": "yucatan", "rumbo": "Chichén Itzá", "km": 5.4, "de": 150.0, "grupo": None})))
    assert res["guion"]["viaje"] == "Rumbo a Chichén Itzá5.4 de 150 km", res
    assert "Faltan 144.6 km" in res["guion"]["faltan"], res


def test_a_group_mate_who_is_not_a_friend_sees_why_and_a_friend_does_not(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
perfiles["/api/juntos/persona/6"] = %s;
await ir("#persona/5");
const compa = raiz().querySelector(".pf-via") ? raiz().querySelector(".pf-via").textContent : null;
await ir("#persona/6");
return { compa, amigo: raiz().querySelector(".pf-via") ? raiz().querySelector(".pf-via").textContent : null };
""" % (json.dumps(perfil(relacion="ninguna", grupos=[{"id": 1, "nombre": "Los Trotes"}])),
       json.dumps(perfil(usuario_id=6, relacion="amigo", grupos=[{"id": 1, "nombre": "Los Trotes"}]))))
    assert res["guion"]["compa"] == "Se ven porque los dos están en Los Trotes. Si alguien sale del grupo, dejan de verse."
    assert res["guion"]["amigo"] is None


@pytest.mark.parametrize("relacion,texto", [("ninguna", "Cuando Dani acepte"), ("pidio", "Dani te mandó una solicitud")])
def test_limited_answer_shows_the_card_and_no_numbers_or_cards(web_ctx, relacion, texto):
    m, uid, bid, answers = _mundo(web_ctx)
    limitada = {"limitada": True, "relacion": relacion, "id": 5, "usuario": "dani", "nombre": "Dani Rosas", "viste": [], "yo": 1}
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
return { candado: raiz().querySelector(".pf-candado").textContent, numeros: numeros(), cuerpo: raiz().querySelectorAll(".pf-cuerpo").length,
  botones: botones() };
""" % json.dumps(limitada))
    out = res["guion"]
    assert out["candado"].startswith("Todavía no son amigos") and texto in out["candado"]
    assert out["numeros"] == [] and out["cuerpo"] == 0
    assert out["botones"] == (["Aceptar solicitud", "Ahora no"] if relacion == "pidio" else ["Agregar"])


def test_what_the_person_does_not_share_is_said_and_paused_says_so(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    cierra = perfil(comparte={"plan": False, "actividades": False}, actividades=None, sellos=None, sellos_n=0, viaje=None, km_total=None,
                    semana={"minutos": 40, "objetivo": None, "faltan": []}, progreso=None,
                    hechos={"racha": None, "mas_larga_km": None, "mas_larga_tipo": None, "carreras": None, "proxima": None})
    pausa = perfil(pausa=True, comparte={"plan": False, "actividades": False}, actividades=None, sellos=None, sellos_n=0, viaje=None,
                   km_total=None, semana=None, progreso=None,
                   hechos={"racha": None, "mas_larga_km": None, "mas_larga_tipo": None, "carreras": None, "proxima": None})
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
perfiles["/api/juntos/persona/6"] = %s;
await ir("#persona/5");
const cerrado = { titulos: titulos(), numeros: numeros(), texto: raiz().textContent };
await ir("#persona/6");
return { cerrado, pausa: raiz().textContent };
""" % (json.dumps(cierra), json.dumps(pausa)))
    cerrado = res["guion"]["cerrado"]
    assert cerrado["titulos"] == ["Esta semana", "Actividades"] and cerrado["numeros"] == ["—km recorridos", "—sellos", "12amigos"]
    assert "No comparte su plan" in cerrado["texto"] and "No comparte sus actividades" in cerrado["texto"]
    assert "Pausó lo que comparte" in res["guion"]["pausa"]


def test_own_profile_has_edit_share_gear_and_marks_only_you_see(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    propio = perfil(usuario_id=uid, usuario="ana", nombre="Ana Prueba", mia=True, relacion="yo", comparte={"plan": False, "actividades": True},
                    interruptores={"plan": False, "actividades": True}, frase="Corro por tacos.", grupos=[{"id": 1, "nombre": "Los Trotes"}])
    answers[f"/api/juntos/persona/{uid}"] = propio
    res = _correr(answers, ["#perfil"], """
const marcas = [...raiz().querySelectorAll(".pf-solo")].map((n) => n.parentNode.parentNode.textContent);
return { botones: botones(), titulo: raiz().querySelector(".pf-titulo").textContent, ajustes: raiz().querySelector(".pf-bar a").getAttribute("href"),
  via: !!raiz().querySelector(".pf-via"), marcas, amigos: raiz().querySelector(".pf-num-liga") ? raiz().querySelector(".pf-num-liga").getAttribute("href") : null };
""")
    out = res["guion"]
    assert out["botones"] == ["Editar perfil", "Compartir"] and out["titulo"] == "Tu perfil" and out["ajustes"] == "/ajustes"
    assert out["via"] is False and out["amigos"] == "#chats/amigos"
    assert any("Esta semana" in x for x in out["marcas"]) and any("Racha" in x for x in out["marcas"]) and not any("Viaje" in x for x in out["marcas"])


def test_edit_profile_saves_the_line_and_the_two_switches_and_share_copies_the_link(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    answers[f"/api/juntos/persona/{uid}"] = perfil(usuario_id=uid, usuario="ana", mia=True, relacion="yo", frase="Antes")
    res = _correr(answers, ["#perfil"], """
await toca("Editar perfil");
const dialogo = [...document.querySelectorAll("dialog")].at(-1);
const frase = dialogo.querySelector("textarea");
const casillas = [...dialogo.querySelectorAll("input")];
const antes = { frase: frase.value, max: frase.getAttribute("maxlength"), casillas: casillas.map((c) => c.checked),
  liga: dialogo.querySelector('a[href="/perfil"]').textContent };
frase.value = "Ahora corro más";
casillas[0].checked = false;
perfiles["/api/juntos/persona/%d"] = %s;
await toca("Guardar");
const copiado = [];
Object.defineProperty(globalThis.navigator, "clipboard", { value: { writeText: async (t) => { copiado.push(t); } }, configurable: true });
delete globalThis.navigator.share;
await toca("Compartir");
return { antes, enviados: enviados.map((e) => ({ url: e.url, campos: e.campos })), copiado,
  frase: raiz().querySelector(".pf-frase-txt").textContent };
""" % (uid, json.dumps(perfil(usuario_id=uid, usuario="ana", mia=True, relacion="yo", frase="Ahora corro más"))))
    out = res["guion"]
    assert out["antes"] == {"frase": "Antes", "max": "80", "casillas": [True, True], "liga": "Cambiar nombre y foto"}
    guardado = out["enviados"][0]
    assert guardado["url"] == "/api/perfil" and guardado["campos"]["frase"] == "Ahora corro más"
    assert guardado["campos"]["compartir_actividades"] == "0" and guardado["campos"]["compartir_plan"] == "1" and guardado["campos"]["csrf"] is not None
    assert out["copiado"] == ["https://ahilallevas.com/@ana"] and out["frase"] == "Ahora corro más"


def test_friend_actions_post_then_repaint_and_removing_asks_first(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
const out = {};
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
perfiles["/api/juntos/persona/5"] = %s;
respuestas.push({ ok: true, relacion: "enviada" });
await toca("Agregar");
out.tras_agregar = botones();
perfiles["/api/juntos/persona/5"] = %s;
await toca("Solicitud enviada");
out.tras_cancelar = botones();
perfiles["/api/juntos/persona/5"] = %s;
await ir("#hoy");
await ir("#persona/5");
await toca("Son amigos ✓");
out.opciones = [...document.querySelectorAll("dialog .pf-opciones .boton")].map((b) => b.textContent);
await toca("Quitar de mis amigos");
out.pregunta = [...document.querySelectorAll("dialog h3")].map((h) => h.textContent);
out.enviados_antes = enviados.map((e) => e.url);
perfiles["/api/juntos/persona/5"] = %s;
await toca("Quitar");
out.tras_quitar = botones();
out.enviados = enviados.map((e) => e.url);
return out;
""" % (json.dumps(perfil(relacion="ninguna")), json.dumps(perfil(relacion="enviada")), json.dumps(perfil(relacion="ninguna")),
       json.dumps(perfil(relacion="amigo")), json.dumps(perfil(relacion="ninguna"))))
    out = res["guion"]
    assert out["tras_agregar"] == ["Solicitud enviada"] and out["tras_cancelar"] == ["Agregar"]
    assert out["opciones"] == ["Quitar de mis amigos", "Reportar a esta persona", "Bloquear a esta persona", "Cancelar"]
    assert "¿Quitar a Dani de tus amigos?" in out["pregunta"] and "/api/amigos/5/quitar" not in out["enviados_antes"]
    assert out["tras_quitar"] == ["Agregar"]
    assert out["enviados"] == ["/api/amigos/5/pedir", "/api/amigos/5/cancelar", "/api/amigos/5/quitar"]


def test_message_opens_the_chat_the_server_answers(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
respuestas.push({ chat: 77 });
await toca("Mensaje");
return { enviados: enviados.map((e) => e.url), hash: location.hash };
""" % json.dumps(perfil()))
    assert res["guion"] == {"enviados": ["/api/amigos/5/chat"], "hash": "#juntos/77/chat"}


def test_404_and_server_error_states_and_an_old_answer_without_the_new_keys(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    viejo = {k: v for k, v in perfil().items() if k not in ("relacion", "frase", "amigos_n", "km_total", "sellos", "sellos_n", "viaje", "hechos", "viste")}
    res = _correr(answers, ["#viaje"], """
const out = {};
perfiles["/api/juntos/persona/5"] = 404;
await ir("#persona/5");
out.noEsta = raiz().textContent.includes("No encontramos a esta persona");
perfiles["/api/juntos/persona/5"] = 500;
await ir("#persona/6");
perfiles["/api/juntos/persona/6"] = 500;
await ir("#persona/6");
out.error = !!raiz().querySelector(".error-carga");
perfiles["/api/juntos/persona/7"] = %s;
await ir("#persona/7");
out.viejo = { nombre: raiz().querySelector(".pf-nombre").textContent, numeros: numeros(), titulos: titulos() };
return out;
""" % json.dumps(viejo))
    out = res["guion"]
    assert out["noEsta"] is True and out["error"] is True
    assert out["viejo"]["nombre"] == "Dani Rosas" and out["viejo"]["numeros"] == ["—km recorridos", "—sellos", "0amigos"]
    assert "Esta semana" in out["viejo"]["titulos"]


def test_page_carries_the_own_id_for_the_profile_tab(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    assert f'data-yo="{uid}"' in cl.get("/").text


def test_phase4_fixes_own_profile_comes_whole_paused_or_with_the_plan_off(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    propio = perfil(usuario_id=uid, usuario="ana", nombre="Ana Prueba", mia=True, relacion="yo", pausa=True,
                    comparte={"plan": False, "actividades": False}, interruptores={"plan": False, "actividades": True},
                    semana={"minutos": 40, "objetivo": 90, "faltan": ["jueves"]})
    answers[f"/api/juntos/persona/{uid}"] = propio
    res = _correr(answers, ["#perfil"], """
const marcas = [...raiz().querySelectorAll(".pf-solo")].length;
return { titulos: titulos(), texto: raiz().textContent, marcas };
""")
    out = res["guion"]
    assert out["titulos"][:4] == ["Viaje de ahora", "Pasaporte", "Esta semana", "Logros"] and "Actividades" in out["titulos"]
    assert "Pausaste lo que compartes" in out["texto"] and "Pausó lo que comparte" not in out["texto"]
    assert "40 de 90 min" in out["texto"] and "No comparte su plan" not in out["texto"] and "Solo tú lo ves" in out["texto"]
    assert out["marcas"] >= 2


def test_phase4_fixes_a_404_tears_down_a_cached_profile_and_a_failed_refresh_keeps_it(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    res = _correr(answers, ["#viaje"], """
const out = {};
perfiles["/api/juntos/persona/5"] = %s;
await ir("#persona/5");
await ir("#hoy");
perfiles["/api/juntos/persona/5"] = 500;
await ir("#persona/5");
out.tras_500 = raiz().querySelector(".pf-nombre") ? raiz().querySelector(".pf-nombre").textContent : null;
await ir("#hoy");
perfiles["/api/juntos/persona/5"] = 404;
await ir("#persona/5");
out.tras_404 = { nombre: !!raiz().querySelector(".pf-nombre"), noEsta: raiz().textContent.includes("No encontramos a esta persona"),
  guardada: "5" in perfilCache };
return out;
""" % json.dumps(perfil()))
    out = res["guion"]
    assert out["tras_500"] == "Dani Rosas"
    assert out["tras_404"] == {"nombre": False, "noEsta": True, "guardada": False}


def test_phase4_fixes_blocking_forgets_the_cached_profile_and_the_menu_offers_only_what_works(web_ctx):
    m, uid, bid, answers = _mundo(web_ctx)
    desconocida = {"limitada": True, "relacion": "ninguna", "id": 8, "usuario": "sofi", "nombre": "Sofi Luna", "viste": [], "yo": 1}
    pidio = {**desconocida, "relacion": "pidio", "id": 9, "usuario": "mara", "nombre": "Mara Ríos"}
    res = _correr(answers, ["#viaje"], """
const out = {};
perfiles["/api/juntos/persona/5"] = %s;
perfiles["/api/juntos/persona/8"] = %s;
perfiles["/api/juntos/persona/9"] = %s;
const opciones = () => [...document.querySelectorAll("dialog .pf-opciones .boton")].map((b) => b.textContent);
const masBoton = () => [...raiz().querySelectorAll(".pf-bar .boton")].find((b) => b.textContent === "⋯");
await ir("#persona/8");
out.desconocida = !!masBoton();
await ir("#persona/9");
masBoton().click();
await asentar(40);
out.pidio = opciones();
[...document.querySelectorAll("dialog")].pop().close();
await ir("#persona/5");
await toca("Son amigos ✓");
respuestas.push({ ok: true });
await toca("Bloquear a esta persona");
await toca("Bloquear");
await toca("Listo");
out.cache_tras_bloqueo = "5" in perfilCache;
return out;
""" % (json.dumps(perfil()), json.dumps(desconocida), json.dumps(pidio)))
    out = res["guion"]
    assert out["desconocida"] is False
    assert out["pidio"] == ["Reportar a esta persona", "Bloquear a esta persona", "Cancelar"]
    assert out["cache_tras_bloqueo"] is False


def test_the_scene_never_cuts_the_monito_and_the_name_stays_under_the_photo():
    """`slice` scaled the drawing to the width and cut the head; the photo had its own (bigger) em and ran over the name."""
    from pathlib import Path
    sitio = Path(__file__).resolve().parents[1] / "site"
    js, css = (sitio / "vista_perfil.js").read_text(), (sitio / "componentes.css").read_text()
    escena = js[js.index("function perfilEscena"):js.index("function perfilNumero(")]
    assert '"xMidYMax meet"' in escena and "slice" not in escena
    assert ".pf-foto .avatar { width: 100%; height: 100%;" in css
