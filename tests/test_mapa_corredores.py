"""The people on the new big map (site/mapa_grande.js): who runs, the advance with new km and where they stand when they stop."""
import json
import subprocess
from datetime import date

import pytest
import sqlalchemy as sa

from test_sitio_arte import DOM, SITE, con_node
from test_web_viaje_grupo import Mundo
from web import diseno_grupos, viaje_grupo, viajes_en_orden
from web.modelos import Bloqueo, MiembroGrupo


def grupo_en_orden(web_ctx, km, zona="yucatan_orden"):
    m = Mundo(web_ctx, nombres=tuple(km))
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert m.elegir("", pais=zona).status_code == 200
    m.dia(21)
    for quien, n in km.items():
        if n:
            m.corre(quien, 21, n)
    return m


def viaje_activo(m, quien="Ana"):
    return next(x for x in m.ver(quien).json()["orden"]["viajes"] if x["activo"])


KM = {"Ana": 0, "Beto": 9.0, "Carla": 3.0, "Dani": 12.0, "Eli": 5.0}


def test_the_stage_under_way_brings_who_runs_you_and_the_two_with_most_km(web_ctx):
    m = grupo_en_orden(web_ctx, KM)
    peloton = viaje_activo(m)["peloton"]
    en_mapa = [q for q in peloton["corredores"] if q["mapa"]]
    assert len(en_mapa) == 3 and peloton["mas_mapa"] == 2
    assert sum(q["yo"] for q in en_mapa) == 1   # the one who looks, with 0 km too
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    colores = {p["nombre"].split()[0]: p["color"] for p in m.ver("Ana").json()["aporte"]["personas"]}
    assert {q["color"] for q in en_mapa} == {colores[n] for n in ("Ana", "Beto", "Dani")}   # the same colours as the bar
    assert [q["yo"] for q in viaje_activo(m, "Dani")["peloton"]["corredores"] if q["mapa"]].count(True) == 1


def test_the_bar_the_colours_and_the_runners_go_by_milestone_not_by_stage(web_ctx):
    """Pedro: the milestone has several cities, so each one's km (and the colours of the trail) are those of the whole milestone."""
    m = grupo_en_orden(web_ctx, {"Ana": 5.0, "Beto": 90.0, "Carla": 0})   # over the first stage: some km are already of the second
    m.dia(22)
    m.corre("Carla", 22, 30.0)
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    cuerpo = m.ver("Ana").json()
    t = next(x for x in cuerpo["orden"]["viajes"] if x["activo"])
    a, por = cuerpo["aporte"], {e["id"]: e for e in t["etapas"]}
    actual = por[t["ruta_actual"]]
    hechas = [e for e in t["etapas"] if e["hecha"]]
    assert hechas and actual["pieza"] == hechas[0]["pieza"]   # the first stage is done and the same milestone goes on
    km = {p["nombre"].split()[0]: p["km"] for p in a["personas"]}
    assert abs(km["Ana"] - 5.0) < 0.2 and abs(km["Beto"] - 90.0) < 0.2 and abs(km["Carla"] - 30.0) < 0.2, km
    assert a["meta"] == t["piezas"][actual["pieza"]]["meta"]["nombre"]
    assert abs(a["total"] - t["piezas"][actual["pieza"]]["km"]) < 0.3 and abs(a["km"] - 125.0) < 0.3
    # the trail: one line for the whole milestone, the biggest first, cut where the stages meet
    color = {p["nombre"].split()[0]: p["color"] for p in a["personas"]}
    linea = [x["color"] for e in [*hechas, actual] for x in e["reparto"]]
    assert [c for i, c in enumerate(linea) if i == 0 or linea[i - 1] != c] == [color["Beto"], color["Carla"], color["Ana"]]
    for e in hechas:
        assert abs(sum(x["km"] for x in e["reparto"]) - e["km"]) < 0.3
    assert abs(sum(x["km"] for x in actual["reparto"]) - actual["km_hechos"]) < 0.3
    with web_ctx.sesiones() as db:   # the card of Hoy says the same share
        tarjeta = viaje_grupo._tarjeta_hoy(db, m.gid, m.ids["Beto"], date(2026, 11, 22), "es")
    assert abs(tarjeta["mi_km"] - 90.0) < 0.2


def test_paused_and_blocked_people_do_not_run_and_a_trip_not_under_way_has_nobody(web_ctx):
    m = grupo_en_orden(web_ctx, KM)
    with web_ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Dani"]).values(pausado=True))
        db.add(Bloqueo(bloqueador_id=m.ids["Ana"], bloqueado_id=m.ids["Beto"]))
        db.commit()
    peloton = viaje_activo(m)["peloton"]
    assert len(peloton["corredores"]) == 3 and peloton["mas_mapa"] == 0   # Ana, Carla and Eli
    otros = [x for x in m.ver("Ana").json()["orden"]["viajes"] if not x["activo"]]
    assert otros and not any("peloton" in x for x in otros)


def test_the_trip_says_the_km_before_the_last_day_added(web_ctx):
    """The ↻ of the map runs again from there: the same rule as the cards (`km_antes`), alone and in a group; nothing added, no key."""
    from test_viaje_etapas import D0, correr, elegir, persona
    m = grupo_en_orden(web_ctx, {"Ana": 9.0, "Beto": 3.0})
    m.dia(22)
    m.corre("Beto", 22, 5.0)
    t = viaje_activo(m)
    aqui = next(e for e in t["etapas"] if e["id"] == t["ruta_actual"])
    assert aqui["km_hechos"] == 17.0 and t["km_antes"] == 12.0
    assert not any("km_antes" in x for x in m.ver("Ana").json()["orden"]["viajes"] if not x["activo"])
    uid, cl = persona(web_ctx, "antes@x.com")
    elegir(cl, pais="yucatan_orden")
    activo = lambda: next(x for x in cl.get("/api/viaje").json()["orden"]["viajes"] if x["activo"])   # noqa: E731
    assert "km_antes" not in activo()
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 4.0)
    assert activo()["km_antes"] == 0


# ── the map ──
RELOJ = """
let watchers = [];
globalThis.IntersectionObserver = window.IntersectionObserver = class { constructor(fn) { this.fn = fn; watchers.push(this); }
  observe(el) { this.el = el; } unobserve() {} disconnect() { watchers = watchers.filter((x) => x !== this); } };
let frames = [];
globalThis.requestAnimationFrame = window.requestAnimationFrame = (fn) => { frames.push(fn); return frames.length; };
globalThis.cancelAnimationFrame = window.cancelAnimationFrame = () => { frames = []; };
globalThis.innerHeight = 800;
let clock = 0;
const seen = (map) => watchers.filter((w) => w.el === map.box).forEach((w) =>
  w.fn([{ isIntersecting: true, intersectionRect: { height: 440 }, boundingClientRect: { height: 440 } }]));
globalThis.matchMedia = window.matchMedia = () => ({ matches: false, addEventListener() {} });
const pass = (ms) => { for (let i = 0; i < ms; i += 50) { clock += 50; const now = frames; frames = []; now.forEach((f) => f(clock)); } };
const old = MAPA_GRANDE.ultimo;
let copy = false;
const ops = { ...old.ops, quien: "g7", copia: () => copy };
const openMap = (trip) => { const map = MAPA_GRANDE.obtener(trip, { ...ops, estado: { sel: null } });
  document.querySelector(".vo-card").append(map.box); seen(map); return map; };
const memory = () => { const [e, km] = VISTOS.leer(VIAJE_MAPA.llaveKm("g7", old.trip.pais)).valor.split(":"); return { e, km: Number(km) }; };
const withKm = (stage, km) => { const trip = JSON.parse(JSON.stringify(old.trip));
  trip.etapas.forEach((e, i) => { e.estado = i < stage ? "hecha" : i === stage ? "en_curso" : "abierta"; e.km_hechos = i < stage ? e.km : i === stage ? km : 0; });
  trip.ruta_actual = trip.etapas[stage].id; return trip; };
const moved = (map) => map.world.querySelector(".mg-mono-box").style.transform || "";
const trail = (map, i) => (map.world.querySelector(`[data-hecho="${old.trip.etapas[i].id}"]`) || { getAttribute: () => "" }).getAttribute("d").length;
"""


def pantalla(web_ctx, guion):
    from test_mapa_grande import persona_en
    from test_viaje_orden_pantalla import abrir
    m, cl = persona_en(web_ctx, "yucatan_orden", 30.0)
    return abrir(m, cl, "#viaje/mio", RELOJ + guion)


def test_new_km_are_run_once_from_what_this_phone_last_saw(web_ctx):
    out = pantalla(web_ctx, """
const first = openMap(withKm(0, 5)); pass(5000);
const start = { run: !!first.run, moved: moved(first), memory: memory() };
copy = true;
const map = openMap(withKm(0, 14)); pass(2000);
const waiting = { moved: moved(map), trail: trail(map, 0), memory: memory() };   // a copy: at where it was, neither run nor noted
const built = map.world.querySelector(".mg-fijo");
copy = false; await new Promise((ok) => setTimeout(ok, 350));
pass(600 + 1400);
const half = { moved: moved(map), trail: trail(map, 0), memory: memory(), center: [map.camera.state.cx, map.camera.state.cy] };
pass(4000);
const end = { moved: moved(map), trail: trail(map, 0), memory: memory(), run: map.run, same: map.world.querySelector(".mg-fijo") === built,
  center: [map.camera.state.cx, map.camera.state.cy], home: map.home() };
const again = openMap(withKm(0, 14)); pass(100);
localStorage.clear();   // another phone of the same account: only what the server keeps
const other = openMap(withKm(0, 14)); pass(100);
return { start, waiting, half, end, again: !!again.run, other: !!other.run };
""")
    assert out["start"]["run"] is False and out["start"]["moved"] == "" and out["start"]["memory"]["km"] == 5   # the first time: still, noted
    assert out["waiting"]["moved"] and out["waiting"]["memory"]["km"] == 5
    assert out["half"]["moved"] not in ("", out["waiting"]["moved"]) and out["half"]["memory"]["km"] == 5
    assert 0 < out["waiting"]["trail"] < out["half"]["trail"] < out["end"]["trail"]
    assert out["end"]["moved"] == "" and out["end"]["memory"]["km"] == 14 and out["end"]["run"] is None and out["end"]["same"]   # nothing was rebuilt
    assert abs(out["end"]["center"][0] - out["end"]["home"][0]) < 2 and abs(out["end"]["center"][1] - out["end"]["home"][1]) < 2
    assert out["half"]["center"] != out["end"]["center"] and out["again"] is False and out["other"] is False


def test_a_finished_stage_is_run_to_its_end_and_a_jump_starts_at_the_stage_under_way(web_ctx):
    out = pantalla(web_ctx, """
const say = (trip, seen) => { const s = MAPA_GRANDE.newStretches(trip, seen);
  return s && s.map((x) => [trip.etapas.indexOf(x.e), Math.round(x.from), Math.round(x.to)]); };
const id = (i) => old.trip.etapas[i].id;
const L = Math.round(old.trip.etapas[0].km);
const hand = withKm(2, 6); hand.etapas[1].estado = "a_medias";
return { L, next: say(withKm(1, 4), { e: id(0), km: 10 }), jump: say(withKm(3, 4), { e: id(0), km: 10 }), hand: say(hand, { e: id(1), km: 3 }),
  less: say(withKm(0, 4), { e: id(0), km: 9 }), first: say(withKm(0, 4), null), none: say(withKm(0, 4), undefined) };
""")
    assert out["next"] == [[0, 10, out["L"]], [1, 0, 4]] and out["jump"] == [[3, 0, 4]]
    assert out["hand"] is None and out["less"] is None and out["first"] is None and out["none"] is None


def test_the_whole_view_does_not_run_and_new_km_with_the_map_open_do_unless_the_window_was_moved(web_ctx):
    out = pantalla(web_ctx, """
const estado = { sel: null };
const ask = (trip) => { const map = MAPA_GRANDE.obtener(trip, { ...ops, estado }); return map; };
const map = ask(withKm(0, 5)); document.querySelector(".vo-card").append(map.box); seen(map); pass(200);
map.show("far"); ask(withKm(0, 9)); pass(1000);
const far = { frames: frames.length, pending: !!map.run, km: memory().km };
map.show("near"); pass(5000);
const near = { run: map.run, km: memory().km };
ask(withKm(0, 14)); pass(1500);
map.run.follow = false; const where = map.camera.state.cx; pass(5000);
return { far, near, km: memory().km, kept: map.camera.state.cx === where };
""")
    assert out["far"] == {"frames": 0, "pending": True, "km": 5}
    assert out["near"] == {"run": None, "km": 9} and out["km"] == 14 and out["kept"]


@pytest.mark.parametrize("zona", ["yucatan_orden", "baja_california", "camino_santiago", "holanda_orden"])
def test_three_runners_stand_in_view_and_cover_no_place_route_name_or_button(web_ctx, zona):
    from test_mapa_grande import persona_en
    from test_viaje_orden_pantalla import abrir
    m, cl = persona_en(web_ctx, zona, 20.0)
    out = abrir(m, cl, "#viaje/mio", """
const base = MAPA_GRANDE.ultimo.trip, scene = MAPA_GRANDE.scenes[base.pais];
const who = (yo) => ({ color: 1, mapa: true, yo });
const bad = []; let total = 0, above = 0, noSpot = 0;
[[330, 260], [360, 280], [390, 660]].forEach((frame) => base.etapas.forEach((stage) => [0, 0.3, 0.6, 0.97].forEach((share) => {
  const trip = JSON.parse(JSON.stringify(base));
  trip.ruta_actual = stage.id;
  trip.etapas.find((e) => e.id === stage.id).km_hechos = stage.km * share;
  trip.peloton = { corredores: [who(true), who(false), who(false)], mas_mapa: 4 };
  const built = MAPA_GRANDE.plan(trip, scene, { ...MAPA_GRANDE.NEAR, only: stage.id }, frame);
  const { planner, stand, runner, geo } = built;
  const box = planner.taken.find((t) => t.kind === "runner").box;
  const where = `${frame} ${stage.id} ${share}`;
  total += 1;
  if (!stand.free) { noSpot += 1; return; }
  if (!stand.aside) above += 1;
  planner.taken.filter((t) => t.id !== "tail" && !["runner", "ripple"].includes(t.kind) && MAPA_GRANDE.overlaps(t.box, box)).forEach((t) => bad.push(`${where} ${t.kind}:${t.id}`));
  if (planner.samples.some(([x, y]) => x > box[0] && x < box[2] && y > box[1] && y < box[3] && Math.hypot(x - runner[0], y - runner[1]) > 16)) bad.push(`${where} route`);
  const [cx, cy] = geo.reach.project(...MAPA_GRANDE.homeView(built, frame));
  if (box[0] < cx - frame[0] / 2 || box[2] > cx + frame[0] / 2 || box[1] < cy - frame[1] / 2 || box[3] > cy + frame[1] / 2) bad.push(`${where} out of view`);
})));
return { bad, total, above, noSpot };
""")
    print(zona, {k: v for k, v in out.items() if k != "bad"}, len(out["bad"]))
    assert out["bad"] == [], out["bad"][:10]
    assert out["noSpot"] <= out["total"] * 0.25, out


def test_the_summary_button_takes_the_shape_of_its_map_and_the_old_repeat_is_gone(web_ctx):
    out = pantalla(web_ctx, """
const trip = (more) => ({ ...withKm(0, 14), km_antes: 9, resumen: true, ...more });
const button = (map) => map.box.querySelector(".mg-resumen");
const at = (shape, more) => MAPA_GRANDE.obtener(trip(more), { ...ops, resumen: shape, estado: { sel: null } });
const look = (map) => ({ hidden: button(map).hidden, name: button(map).getAttribute("aria-label"), words: button(map).textContent,
  pill: button(map).classList.contains("mg-pastilla"), icon: !!button(map).querySelector("svg") });
const pill = at("pastilla"), round = at("redondo");
const res = { pill: look(pill), round: look(round), nothing: button(at("pastilla", { resumen: undefined })).hidden,
  plain: button(at(undefined)).hidden, repeat: !!round.box.querySelector("#mg-repeat") };
round.box.querySelector("#mg-cerca").click(); res.far = button(round).hidden;
round.show("near"); round.box.querySelector("#mg-cerca").click(); round.box.querySelector("#mg-cerca").click();
res.back = button(round).hidden;
return res;
""")
    assert out["pill"] == {"hidden": False, "name": "Ver resumen", "words": "Ver resumen", "pill": True, "icon": True}
    assert out["round"] == {"hidden": False, "name": "Ver resumen", "words": "", "pill": False, "icon": True}
    assert out["nothing"] is True and out["plain"] is True and out["repeat"] is False
    assert out["far"] is True and out["back"] is False


def test_the_sign_says_each_town_passed_and_they_celebrate_at_the_end_of_a_stage(web_ctx):
    out = pantalla(web_ctx, """
openMap(withKm(0, 1)); pass(100);
const poses = []; const signs = [];
const peloton = CORREDOR.peloton;
CORREDOR.peloton = (...a) => { const p = peloton(...a); const pose = p.pose; p.pose = (m, f) => { poses.push(m); pose(m, f); }; return p; };
const map = openMap(withKm(1, 3)); CORREDOR.peloton = peloton;
const sign = map.box.querySelector(".mg-paso");
poses.length = 0;
for (let i = 0; i < 160; i++) { pass(50); const t = sign.firstChild; if (!t.hidden && signs[signs.length - 1] !== t.textContent) signs.push(t.textContent); }
const order = poses.filter((p, i) => p !== poses[i - 1]);
const names = old.trip.etapas[0].pueblos.filter((p) => p.km > 1).map((p) => p.nombre);
return { signs, order, names, hidden: sign.firstChild.hidden, role: sign.getAttribute("role"), run: map.run,
  clock: MAPA_GRANDE.runClock([{ e: { km: 10 }, from: 0, to: 10 }, { e: { km: 10 }, from: 0, to: 5 }]).end };
""")
    assert out["signs"] and out["signs"][-1] == f"Pasaste por {out['names'][-1]}" and out["hidden"] and out["role"] == "status"
    assert all(s.removeprefix("Pasaste por ") in out["names"] for s in out["signs"])
    assert out["order"] == ["quieto", "corre", "gana", "corre", "quieto"] and out["run"] is None
    assert out["clock"] == 600 + 2800 + 900


def test_only_your_own_monito_opens_the_small_menu_and_a_city_under_it_keeps_its_tap(web_ctx):
    out = pantalla(web_ctx, """
const trip = withKm(0, 14);
trip.peloton = { corredores: [false, true, false].map((yo, i) => ({ color: i + 1, mapa: true, yo })), mas_mapa: 0 };
const tapped = []; ops.tocar = (id) => tapped.push(id);
const map = openMap(trip); pass(100);
const menus = []; const menu = DS.menuChico;
DS.menuChico = (node, options) => { menus.push(options.map((o) => o.texto)); options[1].alElegir(); };
const mine = [...map.box.querySelectorAll('.v-yo')];
const hidden = mine[0].parentNode.children.filter((n) => n.getAttribute("aria-hidden") === "true").length;
const tap = (from, to) => { mine[0].dispatchEvent(Object.assign(new Event("pointerdown"), { clientX: from, clientY: 0 }));
  mine[0].dispatchEvent(Object.assign(new Event("click"), { clientX: to, clientY: 0 })); };
document.elementsFromPoint = () => [];
tap(0, 40); const dragged = menus.length;
tap(0, 0); const opened = menus.length;
document.elementsFromPoint = () => [map.box.querySelector(".vo-nodo")];
tap(0, 0);
const far = map.show("far") || [...map.box.querySelectorAll(".v-yo")].length;
DS.menuChico = menu;
return { mine: mine.length, hidden, dragged, opened, total: menus.length, menu: menus[0], tapped: tapped.length, far, role: mine[0].getAttribute("role") };
""")
    assert out["mine"] == 1 and out["role"] == "button" and out["dragged"] == 0 and out["opened"] == 1
    assert out["menu"] == ["Ver mi monito", "Bailar"] and out["total"] == 1 and out["tapped"] == 1 and out["far"] == 0, out


@pytest.mark.parametrize("zona", ["yucatan_orden", "baja_california", "camino_santiago", "holanda_orden"])
def test_the_summary_button_covers_no_name_runner_nor_the_center_button_as_the_map_opens(web_ctx, zona):
    from test_mapa_grande import persona_en
    from test_viaje_orden_pantalla import abrir
    m, cl = persona_en(web_ctx, zona, 20.0)
    out = abrir(m, cl, "#viaje/mio", """
const base = MAPA_GRANDE.ultimo.trip, scene = MAPA_GRANDE.scenes[base.pais];
const bad = []; let total = 0;
const spots = { "mg-column": (w, h, s) => [w - 8 - s.wide, h - 156, w - 8, h - 112], "mg-left": (w, h, s) => [8, h - 52, 8 + s.wide, h - 8],
  "mg-top": (w, h, s) => [w - 8 - s.wide, s.top, w - 8, s.top + 44], "mg-top-left": (w, h, s) => [8, s.top, 8 + s.wide, s.top + 44] };
const used = {};
// the small map of a group (round, the stage under way), and the pill of the trip page and the full screen, at 360 px of phone
const shapes = [[{ wide: 44, top: 8 }, true, [[288, 224], [336, 262], [360, 280]]],
  [{ wide: 136, top: 60 }, false, [[328, 440], [360, 600], [390, 660]]]];
shapes.forEach(([size, small, frames]) => frames.forEach((frame) => base.etapas.forEach((stage) => [0.1, 0.5, 0.9].forEach((share) => {
  const trip = JSON.parse(JSON.stringify(base));
  trip.ruta_actual = stage.id;
  trip.etapas.find((e) => e.id === stage.id).km_hechos = stage.km * share;
  const built = MAPA_GRANDE.plan(trip, scene, { ...MAPA_GRANDE.NEAR, only: small ? [stage.id] : null }, frame);
  const middle = built.geo.reach.project(...MAPA_GRANDE.homeView(built, frame));
  const name = MAPA_GRANDE.summarySpot(built, middle, frame, size);
  used[name] = (used[name] || 0) + 1; total += 1;
  const [dx, dy] = [middle[0] - frame[0] / 2, middle[1] - frame[1] / 2];
  const box = spots[name](...frame, size).map((v, i) => v + (i % 2 ? dy : dx));
  built.planner.taken.filter((t) => ["label", "runner"].includes(t.kind) && MAPA_GRANDE.overlaps(t.box, box))
    .forEach((t) => bad.push(`${frame} ${stage.id} ${share} ${t.kind}:${t.id}`));
  const center = [frame[0] - 52, frame[1] - 104, frame[0] - 8, frame[1] - 60];
  const here = spots[name](...frame, size);
  if (MAPA_GRANDE.overlaps(here, center)) bad.push(`${frame} ${stage.id} ${share} over the center button`);
}))));
return { bad, total, used };
""")
    print(zona, out["used"], len(out["bad"]), "/", out["total"])
    assert out["bad"] == [], out["bad"][:10]


@con_node
def test_the_arrival_video_has_everybody_with_their_face_and_the_km_of_the_milestone():
    """Before: one runner without a face, «Llegaste» in a group too, and the km of the last stage only."""
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "viaje_dibujos.js", "viaje_orden.js"))
    js = """
let visto = null;
globalThis.ESCENAS = { abrir(o) { visto = o.llegada; return true; } };
const pueblo = (nombre) => [{ nombre, dibujo: "casa" }];
const etapa = (id, pieza, km) => ({ id, pieza, km, escena: id, meta: false, pueblos: pueblo(id) });
const etapas = [etapa("a", 0, 40), etapa("b", 0, 30), etapa("c", 1, 50), etapa("d", 1, 20)];
const cara = (n) => ({ foto: `/f/${n}`, color: n, reloj: false, yo: n === 1, mapa: n <= 3 });
const peloton = { corredores: [1, 2, 3, 4, 5, 6].map(cara), mas: 2, mas_mapa: 5 };
const mira = (trip, e, ops) => { VIAJE_ORDEN.abrirLlegada(trip, e, null, ops);
  return { fotos: visto.corredores.map((q) => q.foto), resto: visto.resto, grupo: visto.grupo, km: visto.km }; };
console.log(JSON.stringify([mira({ pais: "x", etapas, peloton }, etapas[1], { grupo: true, corredor: {} }),
  mira({ pais: "x", etapas, peloton }, etapas[2], { grupo: true, corredor: {} }),
  mira({ pais: "x", etapas }, etapas[3], { grupo: false, corredor: { foto: "/f/yo" } })]));
"""
    out = json.loads(subprocess.run(["node"], input=DOM + fuente + js, capture_output=True, text=True, check=True).stdout)
    seis = [f"/f/{n}" for n in range(1, 7)]
    assert out == [{"fotos": seis, "resto": 2, "grupo": True, "km": 70}, {"fotos": seis, "resto": 2, "grupo": True, "km": 50},
                   {"fotos": ["/f/yo"], "resto": 0, "grupo": False, "km": 70}]


def test_a_stage_repeated_by_hand_is_measured_on_its_own(web_ctx):
    m = grupo_en_orden(web_ctx, {"Ana": 70.0, "Beto": 0})
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    hecha = next(e for e in viaje_activo(m)["etapas"] if e["hecha"])
    m.dia(23)
    assert m.elegir(hecha["id"], pais="yucatan_orden").status_code == 200
    m.corre("Beto", 23, 4.0)
    a = m.ver("Ana").json()["aporte"]
    assert "meta" not in a and a["total"] == hecha["km"] and a["km"] < 10
