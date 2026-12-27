"""The layered big map (site/mapa_grande.js + mapa_grande_baja.js): the logic in node (pure parts, the plan of Baja at both zooms,
the drag, the handoff, the waking of what rests, the taps) and what the files must keep (loaded with the trip page only, CSS that
animates only transform/opacity and only without reduced motion). The plain maps are tested where they were (test_viaje_orden_pantalla.py)."""
import json
import re
import subprocess

import pytest
import yaml

from ayudas import csrf_de
from test_pantallas_node import Mundo
from test_viaje_orden_pantalla import abrir, persona_en_baja
from web import viajes_en_orden
from web.sitio import ESTATICOS_SITE

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SCENE_FILES = ("mapa_grande.js", "mapa_grande_comun.js", "mapa_grande_baja.js", "mapa_grande_camino.js", "mapa_grande_yucatan.js",
               "mapa_grande_holanda.js")
PURE = """
const fs = require("fs");
const vm = require("vm");
vm.runInThisContext(fs.readFileSync(process.argv[1] || "site/mapa_grande.js", "utf8") + "\\n;globalThis.MAPA_GRANDE = MAPA_GRANDE;");
const G = globalThis.MAPA_GRANDE;
"""


def node(script):
    """Runs `script` (after loading mapa_grande.js alone, with no DOM) and returns what it prints as JSON."""
    run = subprocess.run(["node", "-e", PURE + script], capture_output=True, text=True, cwd=str(ROOT))
    assert run.returncode == 0, run.stderr[-1500:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def test_the_random_numbers_and_the_geometry_are_the_same_every_time():
    out = node("""
const a = G.seeded(5), b = G.seeded(5), c = G.seeded(6);
const sa = [a(), a(), a()], sb = [b(), b(), b()];
const square = [[0, 0], [10, 0], [10, 10], [0, 10]];
const l = [[0, 0], [30, 40]];
console.log(JSON.stringify({ same: sa.join() === sb.join(), other: c() !== sa[0], inRange: sa.every((x) => x >= 0 && x < 1),
  inside: [G.insidePolygon(square, 5, 5), G.insidePolygon(square, 15, 5), G.insidePolygon(square, -1, 5)],
  overlap: [G.overlaps([0, 0, 10, 10], [5, 5, 15, 15]), G.overlaps([0, 0, 10, 10], [10, 0, 20, 10]), G.overlaps([0, 0, 10, 10], [12, 0, 20, 10], 3)],
  samples: G.sampleLines([l], 5).length, first: G.sampleLines([l], 5)[0], last: G.sampleLines([l], 5).slice(-1)[0] }));
""")
    assert out["same"] and out["other"] and out["inRange"]
    assert out["inside"] == [True, False, False]
    assert out["overlap"] == [True, False, True]   # touching is not overlapping; a gap of 3 makes 2 px apart overlap
    assert out["samples"] == 11 and out["first"] == [0, 0] and out["last"] == [30, 40]


def test_the_quick_land_test_agrees_with_the_polygon_away_from_its_edges():
    out = node("""
const poly = [[10, 10], [200, 30], [180, 300], [90, 260], [60, 120], [10, 200]];
const quick = G.landTest(poly, 320, 2);
const random = G.seeded(9);
let checked = 0, wrong = 0;
for (let i = 0; i < 4000; i++) {
  const x = random() * 220, y = random() * 320;
  const near = poly.some((p, k) => { const q = poly[(k + 1) % poly.length]; const dx = q[0] - p[0], dy = q[1] - p[1];
    const t = Math.max(0, Math.min(1, ((x - p[0]) * dx + (y - p[1]) * dy) / (dx * dx + dy * dy))); return Math.hypot(x - p[0] - t * dx, y - p[1] - t * dy) < 3; });
  if (near) continue;
  checked++;
  if (quick(x, y) !== G.insidePolygon(poly, x, y)) wrong++;
}
console.log(JSON.stringify({ checked, wrong, outside: quick(-5, 50), below: quick(100, 400) }));
""")
    assert out["checked"] > 3000 and out["wrong"] == 0 and out["outside"] is False and out["below"] is False


def test_the_planner_keeps_things_off_the_route_and_off_each_other():
    out = node("""
const p = G.createPlanner([[[0, 0], [100, 0]]]);
const onRoute = p.free([40, -3, 50, 3]), besideRoute = p.free([40, 8, 50, 20]);
p.add("a", "a", [40, 8, 50, 20]);
console.log(JSON.stringify({ onRoute, besideRoute, again: p.free([45, 10, 60, 25]), apart: p.free([80, 10, 90, 20]) }));
""")
    assert out == {"onRoute": False, "besideRoute": True, "again": False, "apart": True}


def test_what_is_far_from_the_window_rests_and_wakes_a_little_before_it_comes_in():
    out = node("""
const items = [[0, 0, 10, 10], [150, 0, 160, 10], [400, 0, 410, 10], [0, 700, 10, 710]].map((sweep) => ({ sweep }));
const view = { x: 0, y: 0, w: 360, h: 440 };
console.log(JSON.stringify({ margin: G.WAKE_MARGIN, now: G.awakeIndexes(items, view, 140),
  justOutside: G.awakeIndexes([{ sweep: [450, 100, 460, 110] }], view, 140), farOutside: G.awakeIndexes([{ sweep: [520, 100, 530, 110] }], view, 140),
  below: G.awakeIndexes([{ sweep: [10, 560, 20, 570] }], view, 140), movedDown: G.awakeIndexes(items, { ...view, y: 600 }, 140) }));
""")
    assert out["now"] == [0, 1, 2]   # the one at x 400 is 40 px past the right edge: in the margin, awake; the one 260 px below the window rests
    assert out["justOutside"] == [0] and out["farOutside"] == []
    assert out["below"] == [0] and out["movedDown"] == [3]


def test_the_map_has_no_color_of_its_own_and_is_loaded_only_with_the_trip_page():
    for name in SCENE_FILES:
        text = (SITE / name).read_text(encoding="utf-8")
        assert not re.search(r"#[0-9a-fA-F]{6}\b|\brgba?\(", text), name
        assert max(len(line) for line in text.splitlines()) <= 140, name
        assert name in ESTATICOS_SITE
    index = (SITE / "index.html").read_text(encoding="utf-8")
    for name in SCENE_FILES:
        assert f'<link rel="x-diferido" id="dif-{name.replace("_", "-").replace(".", "-")}" href="{name}">' in index and f'<script src="{name}"' not in index
    order = ["dif-viaje-orden-js", "dif-mapa-grande-js", "dif-mapa-grande-comun-js", "dif-mapa-grande-baja-js", "dif-viaje-js"]
    assert [index.index(x) for x in order] == sorted(index.index(x) for x in order)   # the shared drawings come before the scenes
    for scene in ("camino", "yucatan", "holanda"):
        assert index.index("dif-mapa-grande-comun-js") < index.index(f"dif-mapa-grande-{scene}-js") < index.index("dif-viaje-js")
    assert 'VERSION = "v431"' in (SITE / "sw.js").read_text(encoding="utf-8")


def test_the_big_map_reuses_the_handoff_and_does_not_copy_it():
    text = (SITE / "mapa_grande.js").read_text(encoding="utf-8")
    assert "handoffStep" in text and "VIAJE_MAPA" in text
    assert "HANDOFF_MARGIN_PX" not in text and "function handoffStep" not in text
    assert "setAttribute(\"viewBox\"" not in text   # dragging never touches the viewBox


def test_what_moves_animates_only_transform_and_opacity_and_only_without_reduced_motion():
    css = (SITE / "viaje.css").read_text(encoding="utf-8")
    keyframes = re.findall(r"@keyframes (mg-[a-z]+) \{(.*?)\n?\}(?=\n@|\n\n|\n[.:@/])", css, flags=re.S)
    assert {name for name, _ in keyframes} >= {"mg-bob", "mg-sway", "mg-drift", "mg-fly", "mg-run", "mg-leap", "mg-flap"}
    for name, body in keyframes:
        properties = set(re.findall(r"([a-z-]+)\s*:", re.sub(r"var\([^)]*\)|calc\([^;]*\)", "", body)))
        assert properties <= {"transform", "opacity"}, (name, properties)
    outside = re.sub(r"@media \(prefers-reduced-motion: no-preference\) \{.*?\n\}\n", "", css, flags=re.S)
    assert not re.search(r"\.mg-[a-z-]+[^{]*\{[^}]*animation[^}]*\}", outside), "an mg- animation outside the no-preference block"
    assert re.search(r"\.mg-caja \{[^}]*aspect-ratio: 360 / 440", css)   # the frame has a fixed height: nothing jumps


REACH_CELL = 8   # px of a cell of the reachable band
SCENES = {"baja_california": ("baja", "baja"), "camino_santiago": ("camino", "camino"), "yucatan_orden": ("yucatan", "yucatan"),
          "holanda_orden": ("holanda", "holanda")}   # the trip -> its scene file mapa_grande_<file>.js and its texts sitio.viaje.<texts>.<id>


def test_every_creature_has_its_name_and_fact_in_both_languages():
    es = yaml.safe_load((ROOT / "i18n" / "es.yaml").read_text(encoding="utf-8"))
    en = yaml.safe_load((ROOT / "i18n" / "en.yaml").read_text(encoding="utf-8"))
    for file, texts in SCENES.values():
        scene = (SITE / f"mapa_grande_{file}.js").read_text(encoding="utf-8")
        tappable = set(re.findall(r'(?:sea|dry)\("([a-z_]+)", "[a-z_]+", [-\d.]+, [-\d.]+, "[a-z]+", \[[^\]]*\], \{[^}]*react:', scene))
        assert len(tappable) >= 9, file
        for key in tappable:
            for catalog in (es, en):
                assert catalog[f"sitio.viaje.{texts}.{key}"] and catalog[f"sitio.viaje.{texts}.{key}_x"], (file, key)


PLAN = """
const crossesRoute = (built, t) => {   // the drawing of a place touches its own dot, so it is on the piece of route that leaves it
  const spot = [...built.stagePlaces, ...built.towns].find((x) => x.box === t.box);
  if (!spot) return built.planner.onRoute(t.box, 0);
  return built.planner.samples.some(([x, y]) => x > t.box[0] && x < t.box[2] && y > t.box[1] && y < t.box[3]
    && Math.hypot(x - spot.anchor[0], y - spot.anchor[1]) > spot.radius + 6);
};
const trip = MAPA_GRANDE.ultimo.trip;
const scene = MAPA_GRANDE.scenes.baja_california;
const stats = (mode) => {
  const built = MAPA_GRANDE.ultimo.built[mode].built;
  const taken = built.planner.taken;
  const pairs = [];
  const points = ["dot", "node", "runner"];   // a town dot, a stage button and the runner sit on the route itself: they may touch each other
  taken.forEach((a, i) => taken.slice(i + 1).forEach((b) => {
    if (points.includes(a.kind) && points.includes(b.kind) && (a.kind !== "node" || b.kind !== "node")) return;
    if (a.id === b.id || a.kind === "leader" || b.kind === "leader") return;   // a name touches its own place; a thin line is only room
    if (MAPA_GRANDE.overlaps(a.box, b.box)) pairs.push([a.kind + ":" + a.id, b.kind + ":" + b.id]);
  }));
  // the names have a halo and the placer of VIAJE_ORDEN keeps the crossings to a minimum; the dots, buttons and the runner are on the route
  const onRoute = taken.filter((t) => !["dot", "node", "runner", "label", "leader"].includes(t.kind) && crossesRoute(built, t)).map((t) => t.kind + ":" + t.id);
  const outside = taken.filter((t) => t.box[0] < 0 || t.box[1] < 0 || t.box[2] > built.geo.world.w || t.box[3] > built.geo.world.h
    ).filter((t) => t.kind !== "ripple").map((t) => t.kind + ":" + t.id);
  const kept = scene.living.filter((t) => mode === "near" || (t.far !== false && !t.tied));   // a tied thing may be left out of the whole view
  const lost = kept.filter((t) => !built.living.some((l) => l.thing === t)).map((t) => t.id + "@" + t.at);
  return { pairs, onRoute, outside, lost, places: built.stagePlaces.map((s) => s.id), nodes: built.nodes.length, labels: built.labels.map((l) => l.text),
    towns: built.towns.length, decor: built.decor.length, living: built.living.length, ripples: built.ripples.length,
    kinds: [...new Set(built.decor.map((d) => d.name))], world: built.geo.world,
    halves: [built.ripples.filter((r) => r.x < built.geo.world.w / 2).length, built.ripples.filter((r) => r.x >= built.geo.world.w / 2).length],
    runner: built.runner, runnerBox: taken.find((t) => t.kind === "runner").box };
};
"""


def test_baja_has_everything_and_nothing_is_drawn_on_a_name_a_button_the_route_or_another_drawing(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", PLAN + """
const near = stats("near");
MAPA_GRANDE.ultimo.show("far");
const far = stats("far");
return { near, far };
""")
    for mode in ("near", "far"):
        res = out[mode]
        assert res["pairs"] == [], (mode, res["pairs"])
        assert res["onRoute"] == [], (mode, res["onRoute"])
        assert res["outside"] == [], (mode, res["outside"])
        assert res["lost"] == [], (mode, res["lost"])
        assert res["nodes"] == 9
        # a drawing for each of the 9 stage places and the start; in the whole view a place on a narrow strip of land (Cd. Constitución) may have
        # none, because a place that is not on the coast is never drawn over the water
        assert len(res["places"]) == 10 or (mode == "far" and len(res["places"]) >= 8)
        assert len(res["labels"]) >= 10 and {"Ensenada", "Los Cabos", "Cataviña", "La Paz"} <= set(res["labels"])
    near = out["near"]
    assert near["towns"] >= 7 and near["decor"] >= 70 and near["living"] >= 25 and near["ripples"] >= 60
    assert {"cirio", "cardon", "agave", "palma", "mata", "roca"} <= set(near["kinds"])
    assert min(near["halves"]) >= 15   # waves on both seas (they are spread over the whole map, no side is assumed)
    assert out["far"]["living"] >= 12 and out["far"]["world"]["w"] <= 360 and out["far"]["world"]["h"] <= 440
    assert len(near["labels"]) > len(out["far"]["labels"])   # the small towns are named only when close


def test_in_the_whole_view_every_name_touches_its_own_place_and_they_go_in_the_order_of_the_trip(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", """
MAPA_GRANDE.ultimo.show("far");
const built = MAPA_GRANDE.ultimo.built.far.built;
const start = built.lines[0][0];
const points = [{ name: "Tijuana", x: start[0], y: start[1], r: 8 }, ...built.nodes.map((n) => ({ name: n.place.nombre, x: n.x, y: n.y, r: n.r }))];
return points.map((p) => {
  const box = built.labels.find((l) => l.text === p.name).box;
  const gap = (q) => Math.hypot(Math.max(box[0] - q.x, 0, q.x - box[2]), Math.max(box[1] - q.y, 0, q.y - box[3])) - q.r;
  return { name: p.name, own: gap(p), others: Math.min(...points.filter((q) => q !== p).map(gap)), y: (box[1] + box[3]) / 2 };
});
""")
    assert [x["name"] for x in sorted(out, key=lambda x: x["y"])] == [x["name"] for x in out]   # north to south, as the trip goes
    for x in out:
        assert x["own"] <= 12 and x["own"] < x["others"], x


def test_each_animal_lives_where_it_really_lives(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", """
const built = MAPA_GRANDE.ultimo.built.near.built;
const geo = built.geo;
const place = (id) => built.living.filter((l) => l.thing.id === id).map((l) => ({ land: geo.land(l.x, l.y), x: l.x, y: l.y, domain: l.thing.domain, move: l.thing.move }));
const ids = [...new Set(built.living.map((l) => l.thing.id))];
const [px, py] = geo.toXY(-110.31, 24.14);   // La Paz
const [gx, gy] = geo.toXY(-114.06, 27.96);   // Guerrero Negro
const near = (a, bx, by) => Math.hypot(a.x - bx, a.y - by);
const lagoon = (id) => place(id).map((p) => near(p, gx, gy) < near(p, px, py));
return { ids, byId: Object.fromEntries(ids.map((id) => [id, place(id).map((p) => p.land)])),
  shark: place("whale_shark").map((p) => near(p, px, py)), whales: place("gray_whale").map((p) => p.y) , lagoonSide: lagoon("gray_whale"),
  tappable: ids.filter((id) => built.living.find((l) => l.thing.id === id).thing.react) };
""")
    sea = {"gray_whale", "dolphins", "sea_lion", "whale_shark", "pelican", "fishing_boat", "sailboat", "gull"}
    land = {"roadrunner", "coyote", "baja_car"}
    assert sea | land <= set(out["ids"])
    for key in sea:
        assert not any(out["byId"][key]), key   # at sea
    for key in land:
        assert all(out["byId"][key]), key   # on land
    assert out["shark"][0] < 180   # the whale shark is in the bay of La Paz
    assert all(out["lagoonSide"])   # the gray whales are on the side of the lagoons of Guerrero Negro and San Ignacio, not near La Paz
    assert {"gray_whale", "dolphins", "pelican", "whale_shark", "roadrunner", "coyote"} <= set(out["tappable"])


# ── every trip, every mode (close, whole, each piece) at several points of the trip: what the plan must always keep ──
AUDIT = """
const crossesRoute = (built, t) => {   // the drawing of a place touches its own dot, so it is on the piece of route that leaves it
  const spot = [...built.stagePlaces, ...built.towns].find((x) => x.box === t.box);
  if (!spot) return built.planner.onRoute(t.box, 0);
  return built.planner.samples.some(([x, y]) => x > t.box[0] && x < t.box[2] && y > t.box[1] && y < t.box[3]
    && Math.hypot(x - spot.anchor[0], y - spot.anchor[1]) > spot.radius + 6);
};
const base = MAPA_GRANDE.ultimo.trip;
const scene = MAPA_GRANDE.scenes[base.pais];
let WIDTH = 330;
const frameOf = (modeName) => (modeName === "piece" ? [WIDTH, Math.round(WIDTH * 280 / 360)] : [WIDTH, Math.round(WIDTH * 440 / 360)]);
const at = (stageIndex, share) => {
  const trip = JSON.parse(JSON.stringify(base));
  trip.etapas.forEach((e, i) => {
    e.estado = i < stageIndex ? "hecha" : i === stageIndex ? "en_curso" : "abierta";
    e.km_hechos = i < stageIndex ? e.km : i === stageIndex ? e.km * share : 0;
  });
  trip.ruta_actual = trip.etapas[stageIndex].id;
  trip.pieza_actual = trip.etapas[stageIndex].pieza;
  return trip;
};
const POINTS = ["dot", "node", "runner"];   // on the route itself: they may touch each other
const audit = (trip, modeName, piece) => {
  const mode = MAPA_GRANDE[modeName === "piece" ? "PIECE" : modeName === "far" ? "FAR" : "NEAR"];
  const shown = piece === undefined ? trip : { ...trip, pieza: piece, etapas: trip.etapas.filter((e) => e.pieza === piece) };
  const built = MAPA_GRANDE.plan(shown, scene, mode, frameOf(modeName));
  const taken = built.planner.taken;
  const geo = built.geo;
  const problems = [];
  const say = (kind, what) => problems.push(`${kind}: ${what}`);
  taken.forEach((a, i) => taken.slice(i + 1).forEach((b) => {
    if (POINTS.includes(a.kind) && POINTS.includes(b.kind)) return;
    if (a.kind === "ripple" && b.kind === "ripple") return;
    if (a.kind === "leader" || b.kind === "leader") return;   // a thin line is room kept free, not a thing; the crossings are checked below
    if (a.id === b.id) return;   // a name touches its own place
    if ([a.kind, b.kind].includes("runner") && built.stand && !built.stand.free) return;   // with no free spot they stay above their km
    if (MAPA_GRANDE.overlaps(a.box, b.box)) say("overlap", `${a.kind}:${a.id} ${b.kind}:${b.id}`);
  }));
  taken.filter((t) => !["dot", "node", "runner", "label", "leader"].includes(t.kind) && crossesRoute(built, t)).forEach((t) => say("route", `${t.kind}:${t.id}`));
  taken.filter((t) => t.kind !== "ripple" && (t.box[0] < 0 || t.box[1] < 0 || t.box[2] > geo.world.w || t.box[3] > geo.world.h))
    .forEach((t) => say("outside", `${t.kind}:${t.id}`));
  // nothing lost: every thing of the scene that belongs to this map is on it
  const inside = ([lon, lat]) => {
    const [x, y] = geo.toXY(lon, lat);
    return x >= 30 && x <= geo.world.w - 30 && y >= 30 && y <= geo.world.h - 30;
  };
  // a thing tied to a place (flamingos at Celestún) that finds no room beside it is left out of the whole view and the piece, never put elsewhere
  scene.living.filter((t) => !(t.tied && modeName !== "near")).filter((t) => (modeName !== "far" || t.far !== false) && (modeName !== "piece" || (inside(t.at) && t.piece !== false)))
    .filter((t) => !built.living.some((l) => l.thing === t))
    .filter((t) => modeName !== "near" || geo.reach.seen(...geo.toXY(t.at[0], t.at[1])))   // what cannot be seen from the band is in the whole view only
    .forEach((t) => say("lost", `${t.id}@${t.at}`));
  // an animal stays by its own place (at most 110 px of the far-off scale from where the scene puts it), smaller if there is no room
  const { zoom } = geo;   // the same distance on the ground
  built.living.forEach((l) => {
    const [wx, wy] = geo.toXY(l.thing.at[0], l.thing.at[1]);
    if (Math.hypot(l.x - wx, l.y - wy) > (l.thing.tied && modeName !== "near" ? 38 : 112 * zoom)) say("habitat", `${l.thing.id} was moved far from its place (${Math.round(Math.hypot(l.x - wx, l.y - wy))} px)`);
  });
  // each animal in its habitat
  built.living.forEach((l) => {
    const onLand = geo.land(l.x, l.y);
    if (l.thing.domain === "land" && !onLand) say("habitat", `${l.thing.id} on the sea`);
    if (l.thing.domain === "sea" && onLand) say("habitat", `${l.thing.id} on land`);
  });
  built.decor.forEach((d) => { if (!geo.land(d.x, d.y)) say("habitat", `${d.name} planted in the sea`); });
  // names: every place has exactly one, touching it (at most 10 px from its edge) and nearer to it than to any other place; if none fits,
  // a name stands up to 28 px away with a thin line (the very last resort, up to 60). Towns are named too where the map says so.
  const closes = shown.etapas.length === base.etapas.length && shown.etapas[shown.etapas.length - 1].pueblos.slice(-1)[0].id === shown.etapas[0].salida.id;
  const points = built.nodes.map((n) => ({ id: n.id, x: n.x, y: n.y, r: n.r - 3, name: n.place.nombre }));
  if (!closes) { const [x, y] = built.lines[0][0]; points.push({ id: "start", x, y, r: 7, name: shown.etapas[0].salida.nombre }); }
  const townPoints = [];
  shown.etapas.forEach((e) => e.pueblos.slice(0, -1).forEach((town) => {
    const [x, y] = geo.toXY(town.lon, town.lat);
    townPoints.push({ id: town.id, x, y, r: 6, name: town.nombre });
  }));
  const everyPoint = [...points, ...townPoints];
  const gapOf = (box, p) => Math.hypot(Math.max(box[0] - p.x, 0, p.x - box[2]), Math.max(box[1] - p.y, 0, p.y - box[3])) - p.r;
  let worstName = 0;
  const farNames = [];
  points.forEach((p) => {
    const labels = built.labels.filter((l) => l.id === p.id);
    if (labels.length !== 1) { say("name", `${p.name} x${labels.length}`); return; }
    const gap = gapOf(labels[0].box, p);
    worstName = Math.max(worstName, gap);
    const limit = labels[0].far ? 60 : labels[0].leader ? 28 : 10;
    if (gap > limit + 0.5) say("name", `${p.name} is ${Math.round(gap)} px from its place`);
    (mode.townNames ? everyPoint : points).filter((o) => o !== p && !labels[0].far).forEach((o) => {
      const slack = townPoints.includes(o) ? 6.5 : 0.5;
      if (gapOf(labels[0].box, o) < gap - slack) say("name", `${p.name} is nearer to ${o.name}`);
    });
    if (labels[0].far) farNames.push(`${p.name} ${Math.round(gap)} px`);
  });
  const dropped = [];
  if (mode.townNames) {
    townPoints.forEach((p) => {
      const label = built.labels.find((l) => l.id === p.id);
      if (!label) { dropped.push(p.name); return; }
      const gap = gapOf(label.box, p);
      if (gap > (label.far ? 60.5 : label.leader ? 28.5 : 10.5)) say("name", `${p.name} (a town) is ${Math.round(gap)} px from its place ${JSON.stringify(label)} at ${Math.round(p.x)},${Math.round(p.y)} ${trip.ruta_actual}`);
      everyPoint.filter((o) => o !== p && !label.far).forEach((o) => { if (gapOf(label.box, o) < gap - 0.5) say("name", `${p.name} is nearer to ${o.name}`); });
    });
  }
  // the drawings of the places: one each, the start of a circuit has none of its own
  const drawn = built.stagePlaces.map((s) => s.id);
  const centersOf = [...built.nodes.map((n) => ({ id: n.id, x: n.x, y: n.y, r: n.r - 3 })), ...(closes ? [] : [{ id: "start", x: points[points.length - 1].x,
    y: points[points.length - 1].y, r: 6 }])];
  let worstDrawing = 0;
  built.stagePlaces.forEach((s) => {
    const own = centersOf.find((c) => c.id === s.id);
    const edge = gapOf(s.box, own);
    worstDrawing = Math.max(worstDrawing, edge);
    if (edge > (s.leader ? 45.5 : 26.5)) say("place", `the drawing of ${s.id} is ${Math.round(edge)} px from its button`);
    centersOf.filter((c) => c !== own).forEach((c) => { if (gapOf(s.box, c) < edge - 0.5) say("place", `the drawing of ${s.id} is nearer to ${c.id}`); });
    // the real distance of the place to the sea at this scale: only a place on the coast (10 px) may hang its drawing over the water
    const seaAt = (() => { for (let r = 3; r <= 60; r += 3) { for (let i = 0; i < 16; i++) { if (!geo.land(own.x + Math.cos(i * Math.PI / 8) * r,
      own.y + Math.sin(i * Math.PI / 8) * r)) return r; } } return Infinity; })();
    const stage = shown.etapas.find((e) => e.id === s.id);
    const [lon, lat] = stage ? [stage.pueblos[stage.pueblos.length - 1].lon, stage.pueblos[stage.pueblos.length - 1].lat]
      : [shown.etapas[0].salida.lon, shown.etapas[0].salida.lat];
    const coastKm = geo.coastKm(lon, lat) <= 4;   // the real distance to the coast: only a place really on it may hang over the water
    const [bw, bh] = [s.box[2] - s.box[0], s.box[3] - s.box[1]];
    const wet = [0.15, 0.5, 0.85].flatMap((u) => [0.15, 0.5, 0.85].map((v) => [s.box[0] + bw * u, s.box[1] + bh * v])).filter(([x, y]) => !geo.land(x, y));
    if ((wet.length > (seaAt <= 40 ? 3 : 0) || wet.some(([x, y]) => x === (s.box[0] + s.box[2]) / 2 && y === (s.box[1] + s.box[3]) / 2)) && !coastKm) say("place", `the drawing of ${s.id} stands on the sea (${wet.length}/9 points) and the place is ${seaAt} px from it`);
    if (s.leader) {   // a thin line joining a drawing crosses no name, its own place's included
      const end = [Math.max(s.box[0], Math.min(s.box[2], own.x)), Math.max(s.box[1], Math.min(s.box[3], own.y))];
      for (let i = 4; i <= 60; i++) {
        const px = own.x + (end[0] - own.x) * i / 60;
        const py = own.y + (end[1] - own.y) * i / 60;
        const hit = built.labels.find((l) => px > l.box[0] && px < l.box[2] && py > l.box[1] && py < l.box[3]);
        if (hit) { say("place", `the line of the drawing of ${s.id} crosses the name ${hit.text}`); break; }
      }
    }
  });
  // the thin line of a name crosses no other name
  built.labels.filter((l) => l.leader).forEach((l) => {
    const n = built.nodes.find((x) => x.id === l.id);
    if (!n) return;
    const end = [Math.max(l.box[0], Math.min(l.box[2], n.x)), Math.max(l.box[1], Math.min(l.box[3], n.y))];
    for (let i = 4; i <= 60; i++) {
      const px = n.x + (end[0] - n.x) * i / 60;
      const py = n.y + (end[1] - n.y) * i / 60;
      const hit = built.labels.find((o) => o !== l && px > o.box[0] && px < o.box[2] && py > o.box[1] && py < o.box[3]);
      if (hit) { say("name", `the line of ${l.text} crosses the name ${hit.text}`); break; }
    }
  });
  if (new Set(drawn).size !== drawn.length) say("place", "a place drawn twice");
  if (closes && drawn.includes("start")) say("place", "the start of a circuit is drawn twice");
  // every place has its drawing; in the whole view of a crowded trip (the Camino, Holanda) one may have no room: it is counted, not hidden
  const missingDrawings = built.nodes.length + (closes ? 0 : 1) - drawn.length;
  if (missingDrawings > (modeName === "far" ? 2 : 0)) say("place", `${missingDrawings} places have no drawing`);
  return { problems, labels: built.labels.length, living: built.living.length, decor: built.decor.length, ripples: built.ripples.length,
    places: drawn.length, nodes: built.nodes.length, closes, worstName, worstDrawing, farNames, missingDrawings, dropped, towns: townPoints.length,
    leaders: built.labels.filter((l) => l.leader).length };
};
const states = () => {
  const last = base.etapas.length - 1;
  return [[0, 0.5], [Math.floor(last / 2), 0.5], [last, 1]];
};
const run = (widths = [330]) => {
  const out = [];
  const pieces = [...new Set(base.etapas.map((e) => e.pieza))];
  widths.forEach((width) => {
    WIDTH = width;
    states().forEach(([stage, share]) => {
      const trip = at(stage, share);
      ["near", "far"].forEach((mode) => out.push({ width, mode, stage, share, ...audit(trip, mode) }));
      pieces.forEach((piece) => out.push({ width, mode: "piece", piece, stage, share, ...audit(trip, "piece", piece) }));
    });
  });
  return out;
};
"""


def persona_en(web_ctx, zona, km):
    m = Mundo(web_ctx)
    uid, cl = m.persona(f"P{zona[:3]}", con_datos=True)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    csrf = csrf_de(cl.get("/grupos/nuevo").text)
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": zona, "ruta": ""}).status_code == 200
    m.corre(uid, 25, km, "b1")
    cl.get("/api/viaje")
    return m, cl


ZONES = {"baja_california": 70.0, "camino_santiago": 120.0, "yucatan_orden": 150.0, "holanda_orden": 120.0}


DRAG = """
const box = document.querySelector(".mg-caja:not(.mg-pieza)");
const ctl = MAPA_GRANDE.ultimo;
const mundo = ctl.world;
const writes = [];
Object.defineProperty(mundo, "style", { value: new Proxy({}, { set: (t, key, value) => { writes.push(key); t[key] = value; return true; }, get: (t, key) => t[key] }) });
const fixed = mundo.querySelector(".mg-fijo");
const counts = () => fixed.querySelectorAll("*").length;
const sets = [];
const nativeSet = fixed.setAttribute.bind(fixed);
fixed.setAttribute = (k, v) => { sets.push(k); nativeSet(k, v); };
const send = (type, x, y, extra = {}) => box.toca(type, { clientX: x, clientY: y, pointerId: 1, pointerType: "touch", button: 0, timeStamp: Date.now(), ...extra });
"""


def test_dragging_only_slides_the_layers_with_one_write_and_nothing_is_rebuilt(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
const before = { nodes: counts(), cx: ctl.camera.state.cx, cy: ctl.camera.state.cy, vb: fixed.getAttribute("viewBox"), kids: [...mundo.children].map((n) => n.className) };
send("pointerdown", 200, 300);
const moves = 12;
for (let i = 1; i <= moves; i++) send("pointermove", 200 - i * 6, 300 + i * 4);
send("pointerup", 128, 348);
const after = { nodes: counts(), cx: ctl.camera.state.cx, cy: ctl.camera.state.cy, vb: fixed.getAttribute("viewBox"), same: mundo.querySelector(".mg-fijo") === fixed,
  kids: [...mundo.children].map((n) => n.className) };
return { before, after, writes, moves, sets, transform: mundo.style.transform };
""")
    before, after = out["before"], out["after"]
    assert before["kids"] == after["kids"] == ["mg-fijo", "mg-vivo"]   # the two layers, moved together by their parent
    assert after["same"] and before["nodes"] == after["nodes"] and before["vb"] == after["vb"] and out["sets"] == []
    assert after["cx"] > before["cx"] and after["cy"] < before["cy"]   # the world follows the finger
    assert set(out["writes"]) == {"transform"} and len(out["writes"]) <= out["moves"]   # at most one write per move, and only the transform
    assert out["transform"].startswith("translate3d(")


def test_a_tap_is_not_a_drag_and_a_drag_does_not_tap(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
const view = () => [ctl.camera.state.cx, ctl.camera.state.cy];
const start = view();
send("pointerdown", 200, 300); send("pointermove", 203, 302); send("pointerup", 203, 302);
const afterTap = view();
let taps = 0;
const real = ctl.ops.tocar;
ctl.ops.tocar = (...args) => { taps++; };
const button = box.querySelector(".vo-nodo");
let stopped = [];
const click = () => box.toca("click", { target: button, stopPropagation() { stopped.push(true); } });
send("pointerdown", 200, 300);
for (let i = 1; i <= 5; i++) send("pointermove", 200 + i * 5, 300);
send("pointerup", 225, 300);
click();
const afterDrag = stopped.length;
await asentar(3);
click();
return { start, afterTap, afterDrag, afterTapClick: stopped.length };
""")
    assert out["start"] == out["afterTap"]   # under 6 px: a tap
    assert out["afterDrag"] == 1   # the click that ends a drag is stopped before it reaches the stage button
    assert out["afterTapClick"] == 1   # a later click (a real tap) goes through


def test_past_the_vertical_edge_there_is_a_dead_margin_and_then_the_page_scrolls(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
const scrolls = [];
window.scrollBy = (x, y) => scrolls.push(y);
window.scrollY = 600;
Object.defineProperty(document.documentElement, "scrollHeight", { value: 3000, configurable: true });
const cells = ctl.built.near.built.geo.reach.cells;
const highest = cells.reduce((best, cell) => (cell[1] < best[1] ? cell : best));
ctl.camera.centerOn({ x: highest[0], y: highest[1] });   // the window at the top of the reachable band
const start = ctl.camera.viewBox().y;
send("pointerdown", 200, 100);
const log = [];
for (let i = 1; i <= 14; i++) { send("pointermove", 200, 100 + i * 10); log.push([ctl.camera.state.cy, scrolls.length]); }
send("pointerup", 200, 240);
return { scrolls, log, top: ctl.camera.viewBox().y - start };
""")
    assert abs(out["top"]) < REACH_CELL   # the map stayed at its edge (the top cell is a cell inside it)
    first = next(i for i, (_, n) in enumerate(out["log"]) if n)
    assert first >= 3   # 40 px of dead margin (10 px a step): the first steps do nothing
    assert all(s < 0 for s in out["scrolls"])   # then the page follows the finger: down pulls the page back up


def test_the_center_button_brings_the_window_back_and_whole_view_and_back_keep_the_layers(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
const home = [ctl.camera.state.cx, ctl.camera.state.cy];
send("pointerdown", 200, 300);
for (let i = 1; i <= 8; i++) send("pointermove", 200 - i * 10, 300 - i * 12);
send("pointerup", 120, 204);
const moved = [ctl.camera.state.cx, ctl.camera.state.cy];
document.getElementById("mg-center").click(); await asentar(3);
const back = [ctl.camera.state.cx, ctl.camera.state.cy];
const near = { cls: box.className, text: document.getElementById("mg-cerca").textContent, center: document.getElementById("mg-center").hidden };
document.getElementById("mg-cerca").click(); await asentar(3);
const whole = { cls: box.className, text: document.getElementById("mg-cerca").textContent, center: document.getElementById("mg-center").hidden,
  w: ctl.world.style.width, fixed: ctl.world.querySelectorAll(".mg-fijo").length };
document.getElementById("mg-cerca").click(); await asentar(3);
return { home, moved, back, near, whole, again: box.className, sameFixed: ctl.world.querySelector(".mg-fijo") === fixed, backAgain: [ctl.camera.state.cx, ctl.camera.state.cy],
  label: document.getElementById("mg-center").getAttribute("aria-label") };
""")
    assert out["moved"] != out["home"] and out["back"] == out["home"] and out["backAgain"] == out["home"]
    assert "v-pan" in out["near"]["cls"] and out["near"]["text"] == "Ver todo" and out["near"]["center"] is False
    assert "v-pan" not in out["whole"]["cls"] and "mg-todo" in out["whole"]["cls"] and out["whole"]["text"] == "Acercar" and out["whole"]["center"] is True
    assert out["whole"]["fixed"] == 1 and "v-pan" in out["again"]
    assert out["sameFixed"]   # back to the close view: the same layer, not rebuilt
    assert out["label"] == "Volver a mi monito"


def test_tapping_a_stage_keeps_the_map_and_where_it_was_looking(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
send("pointerdown", 200, 300);
for (let i = 1; i <= 6; i++) send("pointermove", 200 + i * 9, 300 + i * 7);
send("pointerup", 254, 342);
const looking = [ctl.camera.state.cx, ctl.camera.state.cy];
box.querySelector(".vo-nodo[data-etapa='bc_catavina']").toca("click"); await asentar(6);
const sheet = document.querySelector("dialog.vo-hoja");
const again = document.querySelector(".mg-caja:not(.mg-pieza)");
return { open: sheet.open, title: sheet.textContent.slice(0, 20), sameBox: again === box, sameFixed: again.querySelector(".mg-fijo") === fixed,
  looking, now: [MAPA_GRANDE.ultimo.camera.state.cx, MAPA_GRANDE.ultimo.camera.state.cy], pressed: box.querySelector(".vo-nodo[data-etapa='bc_catavina']").getAttribute("aria-pressed"),
  ring: !MAPA_GRANDE.ultimo.built.near.mark.hidden };
""")
    assert out["open"] and out["title"].startswith("Cataviña")
    assert out["sameBox"] and out["sameFixed"] and out["looking"] == out["now"]   # the page is repainted on a tap; the map is the one that was there
    assert out["pressed"] == "true" and out["ring"]   # the ring of the chosen stage is in the living layer


def test_what_rests_far_from_the_window_wakes_when_it_comes_close_and_a_tapped_animal_reacts(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
const items = ctl.built.near.items;
const awake = () => items.filter((i) => !i.element.classList.contains("mg-rest")).length;
const first = awake();
ctl.camera.centerOn({ x: ctl.camera.state.cx, y: 1300 });
ctl.schedule();
const south = awake();
const whale = items.find((i) => i.element.getAttribute("data-nombre") === "Ballena gris").element;
box.toca("click", { target: whale }); await asentar(3);
return { total: items.length, first, south, reacts: whale.classList.contains("mv-go"), balloon: document.querySelectorAll(".vr-globo").length,
  text: (document.querySelector(".vr-globo") || { textContent: "" }).textContent, label: whale.getAttribute("aria-label") };
""")
    assert out["first"] < out["total"] / 2 and out["south"] < out["total"] / 2   # most of what lives is resting at any time
    assert out["reacts"] and out["balloon"] == 1 and out["text"].startswith("Ballena gris")
    assert "a tener a sus crías" in out["text"] and out["label"] == "Ver Ballena gris"


def test_a_trip_needs_only_its_scene_and_the_plain_map_stays_for_the_old_zones(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", """
return { baja: MAPA_GRANDE.tiene("baja_california"), other: ["camino_primitivo", "yucatan", "holanda"].map((p) => MAPA_GRANDE.tiene(p)),
  ordered: ["camino_santiago", "yucatan_orden", "holanda_orden"].map((p) => MAPA_GRANDE.tiene(p)),
  plain: document.querySelectorAll(".vo-mapa").length, big: document.querySelectorAll(".mg-caja").length };
""")
    assert out["baja"] and out["other"] == [False, False, False] and out["ordered"] == [True, True, True]   # the classic zones keep their old map
    assert out["plain"] == 0 and out["big"] == 1   # one map on the page, no plain map
    engine = (SITE / "mapa_grande.js").read_text(encoding="utf-8")
    assert "baja" not in engine.lower() and "yucatan" not in engine.lower()   # the engine knows no trip: it is all data and drawings


@pytest.mark.parametrize("zona", list(ZONES))
def test_every_trip_in_every_mode_keeps_everything_in_place_at_several_points_of_the_trip(web_ctx, zona):
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", AUDIT + "return run();")
    assert {r["mode"] for r in out} == {"near", "far", "piece"}
    assert len({(r["stage"], r["share"]) for r in out}) >= 3   # start, middle and end of the trip
    for r in out:
        assert r["problems"] == [], (zona, r["mode"], r.get("piece"), r["stage"], r["problems"])
        assert r["labels"] >= 3 and r["living"] >= 2, (zona, r["mode"], r)
        assert r["decor"] >= 3 or r["mode"] == "far", (zona, r["mode"], r)
        # every stage keeps its drawing (the start of a circuit shares the last one); in the whole view one that cannot touch its dot is left out
        assert r["places"] >= r["nodes"] - (2 if r["mode"] == "far" else 1), (zona, r["mode"], r["places"], r["nodes"])


@pytest.mark.parametrize("zona", list(ZONES))
def test_the_map_opens_with_the_runner_and_at_least_one_place_in_view_anywhere_on_the_trip(web_ctx, zona):
    """Pedro, 2026-12-26: as close as the old maps, but never the runner alone on a bare trail with no city."""
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", """
const ctl = MAPA_GRANDE.ultimo;
const bare = [];
let checked = 0;
const zooms = [];
let proto = ctl.box;
while (!Object.getOwnPropertyDescriptor(proto, "clientHeight")) proto = Object.getPrototypeOf(proto);
[[290, 226], [358, 278], [390, 660]].forEach((frame) => {
  ["clientWidth", "clientHeight"].forEach((name, i) => Object.defineProperty(proto, name, { configurable: true, get: () => frame[i] }));
  ctl.trip.etapas.forEach((stage) => {
    const trip = { ...ctl.trip, ruta_actual: stage.id };
    const map = MAPA_GRANDE.obtener(trip, { ...ctl.ops, estado: {}, frame, onlyCurrent: true });
    const { geo, places } = map.built.near.built;
    zooms.push(Math.round(geo.zoom * 100) / 100);
    for (let i = 0; i <= 20; i++) {
      const at = VIAJE_ORDEN.hastaKm(geo.curveOf(stage), (stage.km * i) / 20).slice(-1)[0];
      const runner = geo.toXY(at[0], at[1]);
      const [cx, cy] = geo.reach.project(...MAPA_GRANDE.homeView({ runner, places }, frame));
      const sees = ([x, y], mx, my) => Math.abs(x - cx) <= frame[0] / 2 - mx && Math.abs(y - cy) <= frame[1] / 2 - my;
      checked += 1;
      if (!sees(runner, 15, 15) || !places.some((p) => sees(p, 20, 20))) bare.push(`${frame} ${stage.id} ${i * 5}%`);
    }
  });
});
return { bare, checked, zooms };
""")
    assert out["checked"] > 500 and out["bare"] == [], (zona, len(out["bare"]), out["checked"], out["bare"][:12])
    assert max(out["zooms"]) == 1.8 and min(out["zooms"]) > 0.8, out["zooms"]   # a very long leg is seen from a little farther


def test_a_map_asked_for_a_taller_place_is_built_to_fill_it(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
const usual = [ctl.camera.state.width, ctl.camera.state.height];
const tall = MAPA_GRANDE.obtener(ctl.trip, { ...ctl.ops, frame: [390, 660] });
const again = MAPA_GRANDE.obtener(ctl.trip, { ...ctl.ops, frame: [390, 660] });
const view = tall.camera.viewBox();
const world = tall.built.near.built.geo.world;
const near = [tall.camera.state.width, tall.camera.state.height];
tall.show("far");
return { usual, near, place: [tall.box.clientWidth, tall.box.clientHeight], isNew: tall !== ctl, kept: again === tall, far: tall.built.far.built.geo.world,
  inside: view.y >= 0 && view.y + view.h <= world.h && view.x >= 0 && view.x + view.w <= world.w };
""")
    assert out["usual"][1] != out["place"][1]
    assert out["near"] == out["place"] and out["far"]["h"] == out["place"][1]   # (the stand-in DOM gives every box one height) no empty band above or below, in either view
    assert out["isNew"] and out["kept"] and out["inside"]


def test_a_new_version_of_the_trip_keeps_the_camera_the_mode_and_the_open_sheet_without_a_flash(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", DRAG + """
send("pointerdown", 200, 300);
for (let i = 1; i <= 6; i++) send("pointermove", 200 + i * 9, 300 + i * 7);
send("pointerup", 254, 342);
box.querySelector(".vo-nodo[data-etapa='bc_catavina']").toca("click"); await asentar(6);
const big = MAPA_GRANDE.ultimo;   // the piece map lives in Tu viaje and in the group screen: one is put on this page to look at it
const made = MAPA_GRANDE.pieza(big.trip, big.trip.pieza_actual, { ...big.ops, estado: {} });
document.querySelector(".vo-card").append(made.box);
if (!made.built) made.build();   // the shim's IntersectionObserver never fires
const piece = made;
const pieceBox = piece.box;
const newer = (trip) => { const copy = JSON.parse(JSON.stringify(trip));
  copy.etapas.forEach((e) => { if (e.estado === "actual") e.km_hechos += 1.5; }); return copy; };
const stateOf = () => ({ box: document.querySelector(".mg-caja:not(.mg-pieza)") === box, mode: ctl.mode,
  camera: [ctl.camera.state.cx, ctl.camera.state.cy], sel: ctl.ops.estado.sel, sheet: document.querySelector("dialog.vo-hoja").open,
  attached: !!box.querySelector(".mg-fijo") && box.querySelectorAll(".mg-fijo").length === 1 });
const before = stateOf();
const asked = MAPA_GRANDE.obtener(newer(ctl.trip), ctl.ops);
const askedPiece = MAPA_GRANDE.pieza(newer(piece.trip), piece.piece, piece.ops);
const near = stateOf();
const refreshed = ctl.signature !== before.signature;
ctl.show("far");
const farBefore = ctl.mode;
MAPA_GRANDE.obtener(newer(newer(ctl.trip)), ctl.ops);
const far = stateOf();
return { before, near, far, farBefore, sameCtl: asked === ctl, samePiece: askedPiece === piece && piece.box === pieceBox,
  pieceBuilt: pieceBox.querySelectorAll(".mg-fijo").length, refreshed };
""")
    assert out["sameCtl"] and out["samePiece"] and out["pieceBuilt"] == 1 and out["refreshed"]
    assert out["near"] == out["before"] and out["before"]["sheet"] and out["before"]["sel"]   # same box, camera, mode, chosen stage, sheet open
    assert out["far"]["mode"] == "far" and out["far"]["box"] and out["far"]["attached"]


def test_the_map_of_a_piece_is_not_dragged_opens_its_sheet_and_reacts_to_a_tap(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", """
const big = MAPA_GRANDE.ultimo;   // the piece map lives in Tu viaje and in the group screen: one is put on this page to look at it
const made = MAPA_GRANDE.pieza(big.trip, big.trip.pieza_actual, { ...big.ops, estado: {} });
document.querySelector(".vo-card").append(made.box);
if (!made.built) made.build();   // the shim's IntersectionObserver never fires
const box = made.box;
const stage = box.querySelector(".vo-nodo");
const animal = [...box.querySelectorAll(".mg-vivo [data-nombre]")][0];
box.toca("click", { target: animal }); await asentar(3);
const balloon = document.querySelectorAll(".vr-globo").length;
stage.toca("click"); await asentar(6);
return { cls: box.className, pan: box.classList.contains("v-pan"), balloon, open: document.querySelector("dialog.vo-hoja").open,
  fixed: box.querySelectorAll(".mg-fijo").length, names: box.querySelectorAll(".vo-nodo").length };
""")
    assert "mg-pieza" in out["cls"] and out["pan"] is False and out["fixed"] == 1 and out["names"] >= 2
    assert out["balloon"] == 1 and out["open"] is True
    css = (SITE / "viaje.css").read_text(encoding="utf-8")
    rule = re.search(r"\.mg-caja\.mg-pieza\s*\{[^}]*\}", css).group(0)
    assert "touch-action" not in rule and "aspect-ratio: 360 / 280" in rule   # a vertical swipe scrolls the page; the frame does not jump


def test_the_map_of_a_piece_is_built_only_when_near_the_screen_and_rests_when_it_leaves(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", """
const watchers = [];
globalThis.IntersectionObserver = class { constructor(fn, opts) { this.fn = fn; this.opts = opts; watchers.push(this); }
  observe(el) { this.el = el; } unobserve() {} disconnect() {} };
const fresh = MAPA_GRANDE.pieza(MAPA_GRANDE.ultimo.trip, MAPA_GRANDE.ultimo.trip.pieza_actual, { estado: {}, abrir: () => {}, alTocar: () => {} });
const box = fresh.box;
const before = [box.querySelectorAll(".mg-fijo").length, box.classList.contains("mg-lejos")];
const mine = watchers.find((w) => w.el === box);
mine.fn([{ isIntersecting: true, target: box }]);
await asentar(8);
const built = box.querySelectorAll(".mg-fijo").length;
mine.fn([{ isIntersecting: false, target: box }]);
const away = box.classList.contains("mg-lejos");
mine.fn([{ isIntersecting: true, target: box }]);
return { before, built, away, back: box.classList.contains("mg-lejos"), margin: mine.opts && mine.opts.rootMargin };
""")
    assert out["before"][0] == 0   # nothing is drawn until it is near the screen
    assert out["built"] == 1 and out["away"] is True and out["back"] is False and "px" in out["margin"]


def test_a_piece_map_coming_near_the_screen_is_built_a_step_per_frame_not_in_one(web_ctx):
    m, cl = persona_en_baja(web_ctx, km=70.0)
    out = abrir(m, cl, "#viaje/mio", """
const watchers = [];
globalThis.IntersectionObserver = class { constructor(fn) { this.fn = fn; watchers.push(this); } observe(el) { this.el = el; } unobserve() {} disconnect() {} };
const frames = [];
globalThis.requestAnimationFrame = (fn) => { frames.push(fn); return frames.length; };
const trip = MAPA_GRANDE.ultimo.trip;
const fresh = MAPA_GRANDE.pieza(trip, trip.pieza_actual, { estado: {}, abrir: () => {}, alTocar: () => {} });
const mine = watchers.find((w) => w.el === fresh.box);
mine.fn([{ isIntersecting: true, target: fresh.box }]);
const seen = [];
let guard = 0;
while (frames.length && guard++ < 20) {
  seen.push([fresh.box.querySelectorAll(".mg-fijo").length, frames.length]);
  frames.shift()();
}
return { seen, built: fresh.box.querySelectorAll(".mg-fijo").length };
""")
    assert out["seen"][0][0] == 0 and len(out["seen"]) >= 3   # nothing at the first frame, and the work goes over three or more frames
    assert all(s[0] == 0 for s in out["seen"]) and out["built"] == 1   # it shows only when the last step is done


def test_without_the_switch_there_is_no_big_map_and_no_piece_map(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Psinswitch", con_datos=True)
    cl.get("/api/viaje")
    out = abrir(m, cl, "#viaje/mio", "return { big: document.querySelectorAll('.mg-caja').length };")
    assert out["big"] == 0   # a person without the ordered trips sees the same page as before


def test_the_index_answers_like_checking_every_box_one_by_one():
    out = node("""
const random = G.seeded(3);
const planner = G.createPlanner([[[10, 10], [300, 260]], [[300, 260], [20, 400]]]);
for (let i = 0; i < 120; i++) { const [x, y] = [random() * 380 - 20, random() * 480 - 20];
  planner.add("thing", String(i), [x, y, x + random() * 90, y + random() * 40]); }
let checked = 0, wrong = 0;
for (let i = 0; i < 3000; i++) {
  const [x, y, gap] = [random() * 420 - 40, random() * 520 - 40, Math.floor(random() * 9)];
  const box = [x, y, x + random() * 120, y + random() * 60];
  const own = i % 3 ? "" : `thing:${i % 120}`;
  const slow = !planner.samples.some(([a, b]) => a > box[0] - gap && a < box[2] + gap && b > box[1] - gap && b < box[3] + gap)
    && !planner.taken.some((t) => `${t.kind}:${t.id}` !== own && G.overlaps(box, t.box, gap));
  checked += slow ? 1 : 0;
  if (planner.free(box, gap, own) !== slow) wrong++;
}
console.log(JSON.stringify({ wrong, checked }));
""")
    assert out["wrong"] == 0 and out["checked"] > 100
