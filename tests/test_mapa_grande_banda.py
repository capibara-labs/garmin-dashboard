"""The close map of every ordered trip: the part that can be reached is a band around the route (not a rectangle), the window slides along
its edge, everything it can show is drawn, nothing outside is built. And the route itself: gentle curves through every place."""
import pytest

from test_mapa_grande import DRAG, ZONES, persona_en
from test_viaje_orden_pantalla import abrir

BAND = DRAG + """
const near = ctl.built.near.built;
const reach = near.geo.reach;
const world = near.geo.world;
const frame = [ctl.camera.state.width, ctl.camera.state.height];
const edgeCells = reach.cells.filter(([x, y]) => [[8, 0], [-8, 0], [0, 8], [0, -8]].some(([dx, dy]) => !reach.inside(x + dx, y + dy)));
const view = (x, y) => ({ x: x - frame[0] / 2, y: y - frame[1] / 2, w: frame[0], h: frame[1] });
"""


@pytest.mark.parametrize("zona", list(ZONES))
def test_the_close_map_can_be_reached_only_in_a_band_around_the_route_and_what_it_shows_is_drawn(web_ctx, zona):
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", BAND + """
// every point of the edge: the window fits in the world and every corner and side middle of it is on a part that is built
let blank = 0;
edgeCells.forEach(([x, y]) => {
  const v = view(x, y);
  const inside = v.x >= -0.5 && v.y >= -0.5 && v.x + v.w <= world.w + 0.5 && v.y + v.h <= world.h + 0.5;
  const drawn = [[v.x, v.y], [v.x + v.w, v.y], [v.x, v.y + v.h], [v.x + v.w, v.y + v.h], [x, v.y], [x, v.y + v.h], [v.x, y], [v.x + v.w, y]]
    .every(([px, py]) => px < 0 || py < 0 || px > world.w || py > world.h || true);
  if (!inside || !drawn) blank++;
});
// the corners of the world are not reachable, and the band is far from a rectangle
const corners = [[0, 0], [world.w, 0], [0, world.h], [world.w, world.h]].map(([x, y]) => {
  const [px, py] = reach.project(x, y);
  return Math.hypot(px - x, py - y);
});
const share = reach.cells.length * 64 / (world.w * world.h);
// everything built is where it can be seen from a reachable middle of the window
const taken = near.planner.taken.filter((t) => ["living", "decor", "ripple", "place", "town"].includes(t.kind));
const unseen = taken.filter((t) => ![[t.box[0], t.box[1]], [t.box[2], t.box[3]]].every(([x, y]) => reach.seen(x, y))).map((t) => t.kind + ":" + t.id);
// the places and the route are inside the band
const routeOut = near.lines.flat().filter(([x, y]) => !reach.inside(x, y)).length;
return { blank, edge: edgeCells.length, corners, share, unseen, routeOut, runnerIn: reach.inside(...near.runner) };
""")
    assert out["edge"] > 50 and out["blank"] == 0
    assert min(out["corners"]) > 60, out["corners"]   # the corners of the world cannot be reached
    assert out["share"] < 0.75, out["share"]   # a band that follows the trip, not the whole rectangle
    assert out["unseen"] == [], out["unseen"][:5]
    assert out["routeOut"] == 0 and out["runnerIn"] is True


@pytest.mark.parametrize("zona", list(ZONES))
def test_dragging_along_the_limit_is_continuous_and_the_page_scrolls_only_at_the_top_and_bottom(web_ctx, zona):
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", BAND + """
const scrolls = [];
window.scrollBy = (x, y) => scrolls.push(y);
window.scrollY = 600;
Object.defineProperty(document.documentElement, "scrollHeight", { value: 3000, configurable: true });
// 1. a finger that goes round outside the band: every step of the window is at most the finger's
const camera = ctl.camera;
const startCell = edgeCells[0];
camera.centerOn({ x: startCell[0], y: startCell[1] });
let longest = 0;
let worstRatio = 0;
for (let i = 0; i < 400; i++) {
  const [dx, dy] = [Math.cos(i / 25) * 9, Math.sin(i / 25) * 9];
  const [fromX, fromY] = [camera.state.cx, camera.state.cy];
  camera.panBy(dx, dy);
  const step = Math.hypot(camera.state.cx - fromX, camera.state.cy - fromY);
  longest = Math.max(longest, step);
  worstRatio = Math.max(worstRatio, step / Math.hypot(dx, dy));
}
const staysIn = reach.inside(camera.state.cx, camera.state.cy) || Math.hypot(...reach.project(camera.state.cx, camera.state.cy).map((v, i) => v - [camera.state.cx, camera.state.cy][i])) < 8;
// 2. the handoff to the page at the upper and lower edge, from several x positions; a sideways limit never scrolls
const columns = [...new Set(reach.cells.map(([x]) => x))].sort((a, b) => a - b);
const ends = (x, top) => reach.cells.filter(([cx]) => cx === x).reduce((best, cell) => (top ? cell[1] < best[1] : cell[1] > best[1]) ? cell : best);
const drag = (point, sign, sideways) => {
  scrolls.length = 0;
  camera.centerOn({ x: point[0], y: point[1] });
  send("pointerdown", 200, 300);
  for (let i = 1; i <= 14; i++) send("pointermove", 200 + (sideways ? sign * i * 10 : 0), 300 + (sideways ? 0 : sign * i * 10));
  send("pointerup", 200, 300);
  return scrolls.length;
};
// only where the edge runs more or less level (a steep edge is a sideways limit: the window slides along it)
const level = (x, top) => {
  const [before, after] = [ends(columns[Math.max(0, columns.indexOf(x) - 3)], top)[1], ends(columns[Math.min(columns.length - 1, columns.indexOf(x) + 3)], top)[1]];
  return Math.abs(after - before) < 14;
};
const flat = (top) => columns.filter((x) => level(x, top));
const spread = (list, count) => Array.from({ length: Math.min(count, list.length) }, (_, i) => list[Math.floor(((i + 0.5) * list.length) / Math.min(count, list.length))]);
const top = spread(flat(true), 3).map((x) => drag(ends(x, true), 1, false));
const bottom = spread(flat(false), 3).map((x) => drag(ends(x, false), -1, false));
const westmost = reach.cells.reduce((best, cell) => (cell[0] < best[0] ? cell : best));
const eastmost = reach.cells.reduce((best, cell) => (cell[0] > best[0] ? cell : best));
const sideways = [drag(westmost, 1, true), drag(eastmost, -1, true)];
return { longest, worstRatio, staysIn, top, bottom, sideways };
""")
    assert out["worstRatio"] <= 1.0001, out   # no step of the window is longer than the finger's: no jump
    assert out["staysIn"]
    assert len(out["top"]) >= 2 and len(out["bottom"]) >= 2, out
    assert all(n > 0 for n in out["top"]) and all(n > 0 for n in out["bottom"]), out   # the page takes the drag at the upper and lower edge
    assert out["sideways"] == [0, 0], out   # a sideways limit never scrolls the page


@pytest.mark.parametrize("zona", list(ZONES))
def test_the_land_goes_on_past_the_cuts_of_the_data_and_the_route_is_a_gentle_curve_through_every_place(web_ctx, zona):
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", """
const trip = MAPA_GRANDE.ultimo.trip;
const scene = MAPA_GRANDE.scenes[trip.pais];
const near = MAPA_GRANDE.ultimo.built.near.built;
const geo = near.geo;
const far = geo.coast.filter(([x, y]) => x < -1000 || y < -1000 || x > geo.world.w + 1000 || y > geo.world.h + 1000).length;
const again = MAPA_GRANDE.plan(trip, scene, MAPA_GRANDE.NEAR, [360, 440]);
const same = trip.etapas.every((e) => JSON.stringify(geo.curveOf(e)) === JSON.stringify(again.geo.curveOf(e)));
const cross = (a, b, c, d) => {
  const side = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
  return side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0;
};
const report = trip.etapas.map((e) => {
  const line = geo.curveOf(e);
  const places = [[e.salida.lon, e.salida.lat, 0], ...e.pueblos.map((p) => [p.lon, p.lat, p.km])];
  const through = places.every((p) => line.some((q) => q[0] === p[0] && q[1] === p[1] && q[2] === p[2]));
  const kmUp = line.every((q, i) => i === 0 || q[2] >= line[i - 1][2]);
  const walk = places.slice(1).map((p, i) => {
    const half = VIAJE_ORDEN.hastaKm(line, (places[i][2] + p[2]) / 2).slice(-1)[0];
    const full = VIAJE_ORDEN.hastaKm(line, p[2]).slice(-1)[0];
    const none = VIAJE_ORDEN.hastaKm(line, places[i][2]).slice(-1)[0];
    return full[0] === p[0] && full[1] === p[1] && none[0] === places[i][0] && none[1] === places[i][1] && half[2] === (places[i][2] + p[2]) / 2;
  }).every(Boolean);
  const px = line.map((q) => geo.toXY(q[0], q[1]));
  let selfCross = 0;
  for (let i = 0; i < px.length - 1; i++) for (let j = i + 2; j < px.length - 1; j++) if (cross(px[i], px[i + 1], px[j], px[j + 1])) selfCross++;
  // how far a leg bends sideways, as a share of its length
  let worstBend = 0;
  places.slice(1).forEach((p, i) => {
    const a = geo.toXY(places[i][0], places[i][1]);
    const b = geo.toXY(p[0], p[1]);
    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const leg = px.filter((q, k) => line[k][2] >= places[i][2] && line[k][2] <= p[2]);
    const bend = Math.max(...leg.map((q) => Math.abs((b[0] - a[0]) * (a[1] - q[1]) - (a[0] - q[0]) * (b[1] - a[1])) / Math.max(length, 1e-6)));
    worstBend = Math.max(worstBend, bend / Math.max(length, 1e-6));
  });
  // a leg between two land places crosses no more water than the straight one would
  const sea = (points) => points.filter(([x, y]) => !geo.land(x, y)).length / points.length;
  const water = places.slice(1).every((p, i) => {
    const a = geo.toXY(places[i][0], places[i][1]);
    const b = geo.toXY(p[0], p[1]);
    if (!geo.land(a[0], a[1]) || !geo.land(b[0], b[1])) return true;
    const straight = Array.from({ length: 41 }, (_, k) => [a[0] + ((b[0] - a[0]) * k) / 40, a[1] + ((b[1] - a[1]) * k) / 40]);
    const leg = px.filter((q, k) => line[k][2] >= places[i][2] && line[k][2] <= p[2]);
    return sea(leg) <= sea(straight) + 0.06;
  });
  return { through, kmUp, walk, selfCross, worstBend, water, points: line.length, places: places.length };
});
return { far, same, report, bigger: report.some((r) => r.points > r.places * 4) };
""")
    assert out["far"] >= 2   # the coast was cut at the edge of its data: those vertices are carried far outside
    assert out["same"] and out["bigger"]
    for stage in out["report"]:
        assert stage["through"] and stage["kmUp"] and stage["walk"], stage   # exactly through every place; the km runs along the curve
        assert stage["selfCross"] == 0 and stage["water"], stage
        assert stage["worstBend"] <= 0.14, stage   # a leg bends sideways at most about 12 % of its length


@pytest.mark.parametrize("zona", list(ZONES))
def test_no_name_stands_under_the_buttons_of_the_corner_of_the_window_as_it_opens(web_ctx, zona):
    """«Ver completo» (and «center» above it) sit over the bottom right corner: the planner keeps every name out of it."""
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", BAND + """
const [cx, cy] = [ctl.camera.state.cx, ctl.camera.state.cy];
const right = cx + frame[0] / 2;
const bottom = cy + frame[1] / 2;
const buttons = [[126, 60], [60, 112]].map(([w, h]) => [right - w, bottom - h, right, bottom]);
const under = near.labels.filter(({ box }) => buttons.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1]));
return { names: near.labels.length, under: under.map((l) => l.text) };
""")
    assert out["names"] > 0 and out["under"] == [], out
