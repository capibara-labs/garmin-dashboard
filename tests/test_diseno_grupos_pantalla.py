"""The redesigned group screens (switch `diseno_grupos`) painted in node with the real answers of the test app: the Chats tab and list,
the group screen map-first, the full screen map, Tu viaje; and the switch off keeps today's screens. See tests/test_pantallas_node.py."""

import re
from pathlib import Path

import pytest

from ayudas import csrf_de, post_grupos
from test_pantallas_node import GO, Mundo, pintar
from web import diseno_grupos, modelos, viajes_en_orden

SITE = Path(__file__).resolve().parent.parent / "site"
pytestmark = pytest.mark.usefixtures("web_ctx")

DUMP = """
const q = (s) => [...document.querySelectorAll(s)];
const txt = (s) => q(s).map((e) => e.textContent.replace(/\\s+/g, " ").trim());
const dump = () => ({
  tabs: q("#tabs .tabs a").map((a) => `${a.dataset.tab}:${a.getAttribute("href")}`),
  insignia: txt("#tabs .tab-cuenta"),
  actual: q("#tabs .tabs a").filter((a) => a.getAttribute("aria-current") === "page").map((a) => a.dataset.tab),
  chats: txt(".fila-chat:not(.dg-ultimo) .fc-n"),
  hash: location.hash,
});
"""


def _montar(ctx, encendido=True, grupos=1, orden=False, ruta="progreso", pais="yucatan"):
    m = Mundo(ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    m.cb = cb
    if encendido:
        with ctx.sesiones() as db:
            diseno_grupos.poner(db, uid, True)
    if orden:
        with ctx.sesiones() as db:
            viajes_en_orden.poner(db, "grupo", m.gid, True)
    m.corre(uid, 23, 6.0, "g1")
    m.corre(bid, 24, 5.0, "g2")
    data = {"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": pais, "ruta": "" if orden else ruta}
    assert cl.post(f"/api/grupos/{m.gid}/viaje/elegir", data=data).status_code == 200
    return m, uid, cl


def _correr(m, cl, guion, rutas=("#viaje",)):
    res = pintar(m.capturar(cl), list(rutas), guion=GO + DUMP + guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    assert res["faltan"] == [], res["faltan"]
    return res["guion"]


def test_switch_off_keeps_todays_screens(web_ctx):
    m, _, cl = _montar(web_ctx, encendido=False)
    out = _correr(m, cl, """
await go("#viaje"); const a = dump();
await go("#chats"); const b = dump();
return { a, b, rastros: q(".dg-grupo, .aporte, .dg-mas, .tabs-chats, .fila-chat").length, chico: q(".chat-chico").length };
""")
    assert out["rastros"] == 0 and out["chico"] >= 1, out
    assert not any(t.startswith("chats:") for t in out["a"]["tabs"]), out["a"]
    assert out["b"]["hash"] != "#chats" or out["b"]["chats"] == [], out["b"]


def test_one_group_chats_tab_opens_that_chat_and_the_group_screen_is_map_first(web_ctx):
    m, uid, cl = _montar(web_ctx)
    assert post_grupos(m.cb, f"/api/grupos/{m.gid}/chat", texto="¿Salimos mañana?").status_code == 200
    out = _correr(m, cl, """
await go("#viaje"); await asentar(40);
const a = dump();
const pantalla = { mapa: q(".dg-mapa").length, barra: q(".aporte").length, ultimo: txt(".dg-ultimo .fc-r"), mas: q(".dg-mas").length,
  chico: q(".chat-chico").length, resumen: q(".sn-panel, .sn-pastilla").length, corridas: q(".sn-corridas li").length,
  titular: txt(".dg-titular, .vr-titular, .sn-titular"), meta: txt(".dg-meta") };
await go("#chats");
return { a, pantalla, tras: dump() };
""")
    assert out["a"]["tabs"][:2] == ["viajes:#viaje", f"chats:#juntos/{m.gid}/chat"], out["a"]
    p = out["pantalla"]
    assert p["mapa"] == 1 and p["barra"] == 1 and p["mas"] == 1 and p["chico"] == 0 and p["resumen"] == 0, p
    assert p["meta"] and p["meta"][0].startswith("Meta:"), p
    assert any("¿Salimos mañana?" in t for t in p["ultimo"]), p
    assert out["tras"]["hash"] == f"#juntos/{m.gid}/chat", out["tras"]


def test_unread_number_is_on_the_chats_tab_and_the_list_has_every_group(web_ctx):
    m, uid, cl = _montar(web_ctx)
    with web_ctx.sesiones() as db:
        from web.modelos import Grupo, MiembroGrupo
        m.otros = []
        for nombre in ("Segundo", "Tercero"):
            g = Grupo(nombre=nombre)
            db.add(g)
            db.flush()
            db.add(MiembroGrupo(grupo_id=g.id, usuario_id=uid, rol="admin"))
            m.otros.append(g.id)
        db.commit()
    for _ in range(3):
        assert post_grupos(m.cb, f"/api/grupos/{m.gid}/chat", texto="hola").status_code == 200
    out = _correr(m, cl, """
await go("#viaje"); await asentar(40);
const a = dump();
await go("#chats"); await asentar(40);
return { a, lista: dump(), filas: q(".fc-lista .fila-chat").length, aria: q("#tabs .tabs a").map((x) => x.getAttribute("aria-label")) };
""")
    assert out["a"]["tabs"][1] == "chats:#chats", out["a"]
    assert out["a"]["insignia"] == ["3"], out["a"]
    assert out["filas"] == 3 and out["lista"]["actual"] == ["chats"], out
    assert any(a and "3" in a for a in out["aria"]), out["aria"]


def test_no_group_chats_tab_offers_to_create_or_join(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Sola", con_datos=True)
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, uid, True)
    out = _correr(m, cl, """
await go("#viaje"); const a = dump();
await go("#chats");
return { a, sin: q(".sn-sin-grupo").length, filas: q(".fila-chat").length, tuViaje: q(".dg-entrada").length };
""")
    assert out["a"]["tabs"][1] == "chats:#chats" and out["sin"] >= 1 and out["filas"] == 0 and out["tuViaje"] == 4, out


def test_ordered_trip_group_has_the_piece_map_and_a_bar_with_one_colour_per_person(web_ctx):
    m, uid, cl = _montar(web_ctx, orden=True, pais="baja_california")
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
const caja = q(".dg-mapa")[0];
return { orden: !!caja && caja.className.includes("dg-orden"), mapa: q(".dg-mapa .mg-caja").length, barra: q(".aporte-barra i").length,
  leyenda: txt(".aporte-it"), total: txt(".aporte-total"), pildora: txt(".dg-pildora") };
""")
    assert out["orden"] and out["mapa"] == 1 and out["barra"] >= 2, out
    assert out["pildora"] == ["Ver completo"] and out["leyenda"], out


def test_classic_group_full_screen_map_opens_and_closes_with_back_and_escape(web_ctx):
    m, uid, cl = _montar(web_ctx)
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
const dentro = () => q(".dg-mapa-dentro .v-mapa").length;
const out = { dentroAntes: dentro() };
window.scrollY = 240;
q(".dg-mapa-toque")[0].click();
out.pleno = q(".dg-pleno").length; out.enPleno = q(".dg-pleno .v-mapa").length; out.dentroAbierto = dentro();
q(".dg-pleno .dg-cerrar")[0].click(); await asentar(10);
out.cerradoPleno = q(".dg-pleno").length; out.devuelto = dentro(); out.scroll = window.scrollY;
q(".dg-mapa-toque")[0].click();
const tecla = new window.Event("keydown", { bubbles: true }); tecla.key = "Escape";
document.dispatchEvent(tecla); await asentar(10);
out.trasEscape = q(".dg-pleno").length; out.devuelto2 = dentro();
q(".dg-mapa-toque")[0].click();
window.dispatchEvent(new window.Event("popstate")); await asentar(10);
out.trasAtras = q(".dg-pleno").length; out.devuelto3 = dentro(); out.inerte = q("body > *").filter((e) => e.inert).length;
return out;
""")
    assert out["dentroAntes"] == 1 and out["pleno"] == 1 and out["enPleno"] == 1 and out["dentroAbierto"] == 0, out
    assert out["cerradoPleno"] == 0 and out["devuelto"] == 1 and out["scroll"] == 240, out
    assert out["trasEscape"] == 0 and out["devuelto2"] == 1, out
    assert out["trasAtras"] == 0 and out["devuelto3"] == 1 and out["inerte"] == 0, out


def test_group_without_a_route_and_paused_keep_todays_rules(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, uid, True)
    out = _correr(m, cl, """
await go("#viaje"); await asentar(30);
return { texto: txt(".dg-grupo")[0], elegir: txt(".dg-grupo .boton"), mapa: q(".dg-mapa").length, barra: q(".aporte").length };
""")
    assert out["mapa"] == 0 and out["barra"] == 0 and "Elegir" in " ".join(out["elegir"]), out
    assert post_grupos(cl, f"/grupos/{m.gid}/pausar", pausado="1").status_code in (200, 303)
    out = _correr(m, cl, """
await go("#viaje"); await asentar(30);
return { texto: txt(".dg-grupo")[0], mapa: q(".dg-mapa").length, ultimo: q(".dg-ultimo").length };
""")
    assert out["mapa"] == 0 and out["ultimo"] == 1, out


def test_walking_miles_and_english_paint(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True, unidades="mi")
    bid, cb = m.persona("Beto")
    m.grupo(uid, bid)
    m.personas = [bid]
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, uid, True)
    m.corre(uid, 24, 4.0, "w1")
    m.viaje_de_grupo(cl, "izamal__caminata")
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
return { meta: txt(".dg-meta"), total: txt(".aporte-total"), titular: txt(".dg-titular") };
""")
    assert out["meta"] and " mi" in out["meta"][0] and " mi" in out["total"][0], out
    res = pintar(m.capturar(cl), ["#viaje"], guion=GO + DUMP + """
await go("#viaje"); await asentar(60);
return { meta: txt(".dg-meta"), tabs: txt("#tabs .tabs a") };
""")
    assert res["errores"] == []
    assert res["guion"]["meta"] and res["guion"]["tabs"], res


def test_chat_header_has_back_and_map_button_and_back_goes_where_it_came_from(web_ctx):
    m, uid, cl = _montar(web_ctx)
    out = _correr(m, cl, f"""
await go("#viaje/g/{m.gid}"); await asentar(30);
await go("#juntos/{m.gid}/chat"); await asentar(30);
const desdeGrupo = {{ atras: txt(".dg-atras .boton"), hrefs: q(".dg-atras a").map((a) => a.getAttribute("href")), actual: dump().actual }};
return {{ desdeGrupo }};
""")
    g = out["desdeGrupo"]
    assert g["hrefs"] == [f"#viaje/g/{m.gid}"] and g["atras"][-1] == "Mapa" and g["actual"] == ["chats"], g


def test_the_chat_shows_the_three_most_active_in_the_list_the_shortcut_and_its_header(web_ctx):
    """The same faces, in the same order, as the group cards (`grupos.caras_de`: most km this week, photo, alphabetical; never the viewer)."""
    from web.modelos import MiembroGrupo
    m, uid, cl = _montar(web_ctx)
    for nombre in ("Carla", "Dani", "Eva"):
        otro, _ = m.persona(nombre, con_datos=False)
        with web_ctx.sesiones() as db:
            db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=otro))
            db.commit()
    caras = next(x for x in cl.get("/api/grupos").json() if x["id"] == m.gid)["caras"]["caras"]
    assert len(caras) == 3
    out = _correr(m, cl, f"""
const caras = (s) => q(s + " .sg-cara").map((e) => e.textContent.trim());
await go("#viaje/g/{m.gid}"); await asentar(40);
const atajo = caras(".dg-ultimo");
await go("#juntos/{m.gid}/chat"); await asentar(40);
return {{ atajo, chat: caras(".dg-atras"), nombre: txt(".dg-atras-n") }};
""")
    esperadas = [c["iniciales"] for c in caras]
    if not any(c["foto"] for c in caras):
        assert out["atajo"] == esperadas and out["chat"] == esperadas, (out, esperadas)
    assert len(out["atajo"]) == 3 and len(out["chat"]) == 3 and out["nombre"], out


def test_more_sheet_lists_everything_and_settings_only_for_the_admin(web_ctx):
    m, uid, cl = _montar(web_ctx)
    guion = """
await go("#viaje"); await asentar(30);
q(".dg-mas")[0].click();
const hoja = [...document.querySelectorAll("dialog")].pop();
return { filas: hoja ? [...hoja.querySelectorAll(".dg-hoja-fila")].map((a) => a.textContent) : null };
"""
    out = _correr(m, cl, guion)
    assert out["filas"] == ["Integrantes", "Invitar", "Cambiar de ruta", "Agregar amigos", "Pausar o salir del grupo", "Ajustes del grupo"], out


def test_contribution_sheet_lists_the_same_people_as_the_bar(web_ctx):
    m, uid, cl = _montar(web_ctx)
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
q(".aporte")[0].click();
const hoja = [...document.querySelectorAll("dialog")].pop();
return { filas: hoja ? [...hoja.querySelectorAll(".dg-aporte-fila")].map((f) => f.textContent.replace(/\\s+/g, " ").trim()) : null,
  barra: q(".aporte-barra i").length };
""")
    assert out["filas"] and len(out["filas"]) == out["barra"], out
    assert any("Tú" in f for f in out["filas"]), out


def test_arrived_group_keeps_the_celebration_and_next_trip_action(web_ctx):
    m, uid, cl = _montar(web_ctx)
    m.corre(uid, 25, 300.0, "g9")
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
return { botones: txt(".dg-grupo .boton"), mapa: q(".dg-mapa").length, ultimo: q(".dg-ultimo").length };
""")
    assert any("siguiente" in b.lower() for b in out["botones"]) and out["ultimo"] == 1, out


def test_tu_viaje_has_the_passport_entry_and_the_group_map_has_no_passport(web_ctx):
    m, uid, cl = _montar(web_ctx)
    m.viaje(cl)
    out = _correr(m, cl, """
await go("#viaje/tu"); await asentar(60);
const mio = { entradas: q(".dg-entrada").map((a) => a.getAttribute("href")), mapa: q(".dg-mapa").length };
await go("#viaje"); await asentar(60);
return { mio, pasaporteEnGrupo: q(".dg-grupo .v-pasaporte, .dg-grupo .pasaporte").length };
""")
    assert out["mio"]["entradas"] == ["#viaje/mio", "#viaje/mio/pasaporte", "#monito", "#viaje/mio"] and out["mio"]["mapa"] == 1, out
    assert out["pasaporteEnGrupo"] == 0, out


def test_a_sheet_over_the_full_screen_map_owns_escape_and_back_and_inert_is_restored(web_ctx):
    m, uid, cl = _montar(web_ctx)
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
const abiertas = () => [...document.querySelectorAll("dialog")].filter((d) => d.open).length;
const aparte = document.getElementById("tabs"); aparte.inert = true;   // inert before the map: it must stay that way
q(".dg-mapa-toque")[0].click();
q(".dg-pleno .aporte")[0].click();
const out = { hoja: abiertas(), pleno: q(".dg-pleno").length };
const tecla = new window.Event("keydown", { bubbles: true }); tecla.key = "Escape";
document.dispatchEvent(tecla); await asentar(5);
out.plenoTrasEscape = q(".dg-pleno").length;
window.dispatchEvent(new window.Event("popstate")); await asentar(10);
out.plenoTrasAtras = q(".dg-pleno").length; out.hojaTrasAtras = abiertas(); out.sigueInerte = aparte.inert === true;
return out;
""")
    assert out["hoja"] == 1 and out["pleno"] == 1, out
    assert out["plenoTrasEscape"] == 1, out   # Escape belongs to the sheet
    assert out["plenoTrasAtras"] == 0 and out["hojaTrasAtras"] == 0 and out["sigueInerte"], out


def test_pulling_down_in_the_chat_scrolls_the_messages_and_never_refreshes_the_page(web_ctx):
    """Pedro, 2026-12-26: in the chat the scroll of the messages got mixed with the apps' pull to refresh."""
    m, uid, cl = _montar(web_ctx)
    out = _correr(m, cl, """
const gid = datos.ui.diseno_grupos.chats[0];
const page = { y: 0 };
Object.defineProperty(window, "scrollY", { configurable: true, get: () => page.y, set: (v) => { page.y = v; } });
window.scrollTo = (x, y) => { page.y = y; };
const pull = (target, dy) => {
  const touch = (type, y) => {
    const ev = { type, target, touches: [{ clientX: 100, clientY: y }], cancelable: true, stop: false, preventDefault() { this.stop = true; } };
    (document.escuchas[type] || []).forEach((f) => f(ev));
    return ev.stop;
  };
  touch("touchstart", 100);
  return touch("touchmove", 100 + dy);
};
await go(`#juntos/${gid}/chat`); await asentar(60);
const list = q(".chat-lista")[0];
const out = {};
list.scrollTop = 50;
out.middle = pull(list, 40);
list.scrollTop = 0;
out.top = pull(list, 40);
out.up = pull(list, -40);
out.tap = pull(list, 3);
out.browserPage = page.y;
navigator.userAgent = "Mozilla/5.0 (Linux; Android 15) AhiLaLlevasApp/1.0 (android)";
pull(list, 40);
out.androidPage = page.y;
await go("#viaje"); await asentar(60);
page.y = 0;
out.other = [pull(q(".dg-grupo")[0], 40), page.y];
return out;
""")
    assert out == {"middle": False, "top": True, "up": False, "tap": False, "browserPage": 0, "androidPage": 1, "other": [False, 0]}, out


def test_the_route_moved_to_the_new_trip_is_told_under_the_map_of_tu_viaje(web_ctx):
    m, uid, cl = _montar(web_ctx)
    m.viaje(cl)   # an old route under way
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    out = _correr(m, cl, """
await go("#viaje/tu"); await asentar(60);
const note = q(".dg-nota-viaje")[0];
return { text: note.textContent, hidden: note.hidden, layered: q(".dg-mapa .mg-caja").length };
""")
    assert "nuevo viaje por" in out["text"] and out["hidden"] is False and out["layered"] == 1, out


def test_the_map_on_the_group_screen_is_dragged_there_and_shows_the_stage_under_way_and_the_next(web_ctx):
    """Pedro, 2026-12-26: the map must move without opening it, with the current route only; and no little squares on the cities."""
    m, uid, cl = _montar(web_ctx, orden=True, pais="baja_california")
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
const box = q(".dg-mapa .mg-caja")[0];
const near = MAPA_GRANDE.ultimo;
const trails = (map) => (map.built.near.fixed.innerHTML.match(/stroke-dasharray/g) || []).length;
const towns = near.trip.etapas.map((e) => e.pueblos.slice(0, -1).map((p) => p.nombre));
const names = [...box.querySelectorAll("text")].map((t) => t.textContent);
const before = [near.camera.state.cx, near.camera.state.cy];
const send = (type, x, y) => box.toca(type, { clientX: x, clientY: y, pointerId: 1, pointerType: "touch", button: 0, isPrimary: true });
send("pointerdown", 200, 200);
for (let i = 1; i <= 6; i++) send("pointermove", 200 - i * 6, 200 - i * 12);
send("pointerup", 164, 128);
const moved = near.camera.state.cx !== before[0] || near.camera.state.cy !== before[1];
const stuck = box.closest("[inert]") !== null;
const here = [trails(near), names.includes(towns[0][0]), names.includes(towns[1][0]), box.querySelectorAll(".vo-nodo").length];
const squares = [...box.querySelectorAll(".vo-nodo")].filter((n) => n.querySelector("rect")).length;
q(".dg-mapa-toque")[0].click(); await asentar(5);
const full = MAPA_GRANDE.ultimo;
return { pan: box.classList.contains("v-pan"), moved, stuck, here, squares, another: full !== near, all: trails(full), stages: near.trip.etapas.length };
""")
    assert out["pan"] and out["moved"] and not out["stuck"], out
    assert out["here"] == [2, True, True, out["stages"]] and out["squares"] == 0, out   # this stage and the next, with their towns
    assert out["another"] and out["all"] == out["stages"], out   # the full screen has all the trails


def test_in_the_apps_the_four_things_of_the_bottom_bar_have_the_same_room():
    """Pedro, 2026-12-26: Viajes, Chats, the play button and Entreno were not evenly spaced."""
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    assert ".tabs.tabs-chats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }" in css
    assert ".flotante.en-barra.en-cuarta { left: 62.5%; }" in css   # the middle of the third of four


def test_the_map_on_the_screen_keeps_the_trail_already_done_and_shows_only_the_next_stage_ahead(web_ctx):
    """Pedro, 2026-12-26: what is behind must be seen, and dotted what comes next (this stage and the next), not the whole trip."""
    m, uid, cl = _montar(web_ctx, orden=True, pais="baja_california")
    m.corre(uid, 25, 200.0, "largo")   # Ensenada (109 km) done, San Quintin under way
    out = _correr(m, cl, """
await go("#viaje"); await asentar(60);
const map = MAPA_GRANDE.ultimo;
const drawn = map.built.near.fixed.innerHTML;
const count = (what) => (drawn.match(what) || []).length;
return { states: map.trip.etapas.map((e) => e.estado).slice(0, 3), done: count(/class="mg-hecho"/g), dotted: count(/stroke-dasharray/g) };
""")
    assert out["states"][:2] == ["hecha", "en_curso"], out
    assert out["done"] == 1 and out["dotted"] == 2, out   # one trail behind; dotted, the stage under way and the next one, nothing farther


@pytest.mark.parametrize("how", ["history.back()", 'key("Escape")', 'q(".resumen-cerrar")[0].click()'])
def test_each_map_of_a_group_has_its_summary_button_and_leaving_it_keeps_the_full_map(web_ctx, how):
    m, uid, cl = _montar(web_ctx, orden=True, pais="yucatan_orden")
    m.cb = None
    url = f"/api/grupos/{m.gid}/viaje/resumen?pais=yucatan_orden"
    captured = m.capturar(cl)
    r = cl.get(url)
    assert r.status_code == 200, r.text
    captured[url] = r.json()
    res = pintar(captured, ["#viaje"], guion=GO + DUMP + """
const entries = [null];
history.pushState = (s) => { entries.push(s); history.state = s; };
history.back = () => { entries.pop(); history.state = entries[entries.length - 1]; window.dispatchEvent({ type: "popstate" }); };
const key = (k) => (document.escuchas.keydown || []).slice().forEach((f) => f({ type: "keydown", key: k, preventDefault() {} }));
let asked = 0; const real = globalThis.fetch;
globalThis.fetch = (u, o) => { if (String(u).includes("/viaje/resumen")) asked += 1; return real(u, o); };
const shown = (s) => q(s).filter((b) => !b.hidden).map((b) => [b.getAttribute("aria-label"), b.textContent]);
await go("#viaje"); await asentar(60);
const out = { small: shown(".dg-mapa .mg-resumen") };
q(".dg-mapa-toque")[0].click(); await asentar(20);
out.full = shown(".dg-pleno .mg-resumen");
const button = q(".dg-pleno .mg-resumen")[0];
button.click(); button.click(); await asentar(80);
out.open = [q(".resumen-capa").length, asked];
""" + how + """; await asentar(20);
out.after = [q(".resumen-capa").length, q(".dg-pleno").length];
key("Escape"); await asentar(20);
out.end = q(".dg-pleno").length;
await go("#hoy"); await asentar(40);
out.hoy = shown("#hoy .mg-resumen, #v-hoy .mg-resumen");
return out;
""")
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    out = res["guion"]
    assert out["small"] == [["Ver resumen", ""]] and out["full"] == [["Ver resumen", "Ver resumen"]], out
    assert out["open"] == [1, 1] and out["after"] == [0, 1] and out["end"] == 0 and out["hoy"] == [], out


def test_a_chat_opened_by_a_direct_link_gets_the_group_name_once_the_list_arrives(web_ctx):
    """`#juntos/<id>/chat` as the first screen (as from a notice): the row is built before the list of groups, then corrected in place."""
    m, uid, cl = _montar(web_ctx)
    with web_ctx.sesiones() as db:
        nombre = db.get(modelos.Grupo, m.gid).nombre
    out = _correr(m, cl, f"""
await go("#viaje"); await asentar(40);
grupoCache.lista = null; grupoCache.grupos = {{}}; grupoMontado = null;   // a cold start: nothing known yet
location.hash = "#juntos/{m.gid}/chat"; window.dispatchEvent(new window.Event("hashchange"));
const antes = txt(".dg-atras-n");
await asentar(80);
return {{ antes, titulo: txt(".dg-atras-n"), mapa: q(".dg-atras a").map((a) => a.getAttribute("aria-label")) }};
""")
    assert out["antes"] in ([], [""]), out   # never the placeholder word «Grupos» while the name is unknown
    assert out["titulo"] == [nombre] and all(nombre in a for a in out["mapa"]), (out, nombre)


def test_the_bottom_card_line_keeps_the_percentage_in_a_node_of_its_own_so_only_the_place_is_cut(web_ctx):
    m, uid, cl = _montar(web_ctx)
    out = _correr(m, cl, """
await go("#viaje"); await asentar(40);
return { pct: txt(".sg-tarjeta .sg-l-pct"), lugar: txt(".sg-tarjeta .sg-l-lugar"), linea: txt(".sg-tarjeta .sg-l") };
""")
    assert out["pct"] and re.fullmatch(r"· \d+ ?%", out["pct"][0]), out
    assert out["lugar"] and out["linea"][0] == out["lugar"][0] + " " + out["pct"][0], out


def test_tu_viaje_shows_the_goal_line_under_its_headline_like_a_group(web_ctx):
    m, uid, cl = _montar(web_ctx)
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "yucatan", "ruta": "izamal"}).status_code == 200
    out = _correr(m, cl, """
await go("#viaje/tu"); await asentar(60);
return { meta: txt(".dg-meta"), titular: txt(".dg-titular") };
""")
    assert out["meta"] and out["meta"][0].startswith("Meta: "), out


def test_the_faces_of_a_chat_leave_no_hole_when_empty_and_never_cover_the_initials():
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    assert ".fc-caras:empty { display: none; }" in css and ".dg-atras-caras:empty { display: none; }" in css
    solapa = re.search(r"\.fc-caras \.sg-cara \+ \.sg-cara \{ margin-left: calc\(-1 \* var\(--space-(\d+)\) / 2\); \}", css)
    assert solapa and int(solapa.group(1)) <= 4   # the overlap stays smaller than the margin around two letters in a 1.5rem circle
    assert "dg-atras-caras .sg-cara + .sg-cara" not in css   # the narrow phones used to hide most of the letters
    assert re.search(r"\.fc-caras \{[^}]*width: 4\.25rem", css)   # three faces still fit: 3 × 1.5rem less two slivers
