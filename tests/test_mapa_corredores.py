"""The people on the new big map (site/mapa_grande.js): who runs, the advance with new km and where they stand when they stop."""
import pytest
import sqlalchemy as sa

from test_web_viaje_grupo import Mundo
from web import diseno_grupos, viajes_en_orden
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
const memory = () => { const k = Object.keys(localStorage).find((x) => x.includes("-g7-")) || VIAJE_MAPA.llaveKm("g7", old.trip.pais);
  return JSON.parse(localStorage.getItem(k)); };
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
return { start, waiting, half, end, again: !!again.run };
""")
    assert out["start"]["run"] is False and out["start"]["moved"] == "" and out["start"]["memory"]["km"] == 5   # the first time: still, noted
    assert out["waiting"]["moved"] and out["waiting"]["memory"]["km"] == 5
    assert out["half"]["moved"] not in ("", out["waiting"]["moved"]) and out["half"]["memory"]["km"] == 5
    assert 0 < out["waiting"]["trail"] < out["half"]["trail"] < out["end"]["trail"]
    assert out["end"]["moved"] == "" and out["end"]["memory"]["km"] == 14 and out["end"]["run"] is None and out["end"]["same"]   # nothing was rebuilt
    assert abs(out["end"]["center"][0] - out["end"]["home"][0]) < 2 and abs(out["end"]["center"][1] - out["end"]["home"][1]) < 2
    assert out["half"]["center"] != out["end"]["center"] and out["again"] is False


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
