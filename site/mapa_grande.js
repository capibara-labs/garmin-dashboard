// The big map of an ordered trip (object `MAPA_GRANDE`), drawn in two layers that are moved together with one CSS transform:
//   - the fixed layer (`.mg-fijo`): sea, land, route, names, drawings of the places, plants. One <svg>, built once. The browser rasterises
//     it in tiles and the drag only slides the layer: no viewBox change, no node rebuilt, one write per frame.
//   - the living layer (`.mg-vivo`): waves, animals, boats, birds, the runner. Each one is a small HTML element that animates only
//     `transform` and `opacity` in CSS, so it keeps moving while the finger drags. Those far outside the window rest (`mg-rest`,
//     paused and not painted) and wake `WAKE_MARGIN` px before they come in.
// The fixed layer is rebuilt only when the zoom (near / whole), the size of a whole view or the walked line of the trip changes.
// A trip needs only data: `MAPA_GRANDE.registrar(country, scene)` (see the scene file of a trip for the format). Python decides the trip;
// here it is only painted. Loaded after viaje_orden.js, which it uses for the stage buttons and the names. No libraries.
const MAPA_GRANDE = (() => {
  const scenes = {};
  const registrar = (country, scene) => { scenes[country] = scene; };
  const tiene = (country) => !!scenes[country];

  const NEAR = { name: "near", pxPerDegree: 130, maxScale: 340, pad: 90, band: true, zoom: 1.8, drawScale: 1.2, placeScale: 1.5,
    runnerScale: 1.65, label: 13.5, townLabel: 12, townNames: true, ripples: 110 };   // as close, and as big, as the classic maps
  // px from the edge of the window [a place, the runner] keep when the map opens: with room for the name and the head, else just in it
  const LEG_SLACK = 0.9;
  const HOME_ROOMS = [[[62, 40], [34, 66]], [[24, 22], [20, 34]]];
  const FAR = { name: "far", pad: 40, reserve: 56, drawScale: 0.55, label: 11, townLabel: 10, townNames: false, ripples: 40, reach: 0.6 };
  // the map of one piece: fitted in its frame like the whole view, with room for the names around, not dragged
  const PIECE = { name: "piece", pad: 36, reserve: 0, drawScale: 0.7, label: 11.5, townLabel: 10, townNames: true, ripples: 16, piece: true,
    reach: 0.6, maxScale: 340 };
  // [how much of its path, how big] a thing tries in turn
  const FIT_STEPS = [[1, 1], [0.5, 1], [0.25, 1], [0.25, 0.8], [0.25, 0.65], [0.25, 0.5]];
  const DRAWING_SHRINKS = [1, 0.88, 0.76, 0.64, 0.52, 0.42];   // how big the drawing of a place is tried in turn
  const TOWN_SHRINKS = [1, 0.85, 0.7];
  const TOWN_SCALE = 0.6;   // the drawing of a small town, of the size of the rest
  const TOUCH_PX = 1;   // between a place and its drawing: they touch
  // a building of the scenery (it could be taken for a place): how far from every place and from the route, and how big
  const BUILDING_CLEAR = { near: [70, 24], far: [26, 9], piece: [30, 12] };
  const BUILDING_SIZE = 0.75;
  const CONTROL_BOX = [140, 60];   // the room of the «Acercar» button in the corner of the whole view
  const TIED_RINGS = [8, 16, 26, 36];   // a thing that belongs to a place stays this near it (smaller, or left out of the mode)
  const FILL_CELL = 40;   // the whole view looks for bare land in cells of this size
  const FILL_GAP = 16;   // and plants only where this much is free around the plant
  const COAST_SEARCH = 60;
  const COAST_KM = 4;   // a place this near the coast (real km, not px) may hang its drawing over the water
  const KM_PER_DEGREE = 111;
  const NEAR_SEA_PX = 40;
  const HABITAT_PX = 112;   // the farthest a living thing is drawn from where the scene puts it (times the zoom)
  const BUILDING_RINGS = [10, 20, 34, 52, 80, 110, 145, 180];
  const LIVING_RINGS = [10, 20, 34, 52, 80, 110];   // px from the wanted place where a thing is looked for
  const PIECE_MARGIN = 30;   // a thing belongs to a piece when its place is at least this far inside the frame (its drawing fits)
  const PIECE_DENSITY = 1.3;   // plants of a habitat per share of it inside the frame (the frame is small: they are packed)
  const PIECE_RATIO = 280 / 360;   // the frame of the plain map of a piece (ALTO_PIEZA / ANCHO of viaje_orden.js)
  const BOX_SIZE = [360, 440];   // the same frame as the plain big map (a fixed height: nothing jumps)
  const DRAG_PX = 6;
  const REACH_PX = 110;   // how far from the route the middle of the close window may go (times the zoom: the same ground)
  const REACH_STEP = 6;   // spacing of the points that stand for the route when the reachable band is worked out
  const CELL = 8;   // px of a cell of the reachable band
  const RIPPLE_DENSITY = 1.8e-4;   // waves per px of the close map that can be seen
  const FAR_PX = 1600;   // how far the land is carried past a cut of the data coast
  const STAGE_GAP_PX = 85;   // least usual distance between the ends of two stages on the close map
  const WAKE_MARGIN = 140;   // px outside the window where a moving thing is already awake
  const WAKE_STEP = 32;   // px the window moves before the rested and the awake are decided again
  const GLIDE_MS = 300;
  const INDEX_PX = 48;   // cell of the index of what is taken
  const STEP_PX = 5;   // spacing of the points that stand for the route when checking that nothing is drawn on it
  const RUNNER_BOX = [-14, -44, 14, 4];   // only when the drawing of the runners is not loaded
  const RUNNER_SIZE = 0.5;   // scale of a runner (corredor.js) for each unit of the `runnerScale` of a mode
  const RUNNER_RAISE = 17.5;   // how much the runners are raised above their exact km, at scale 1
  const STAND_GAPS = [8, 22, 40, 58];   // px from their point where the runners look for a free spot when they stop
  const OWN_ROUTE_PX = 16;   // the route this near their own point does not count as covered
  const STAND_MARGIN = 4;   // px the still runners keep from the edge of the window
  // the buttons in the bottom right corner of the close map, [width, height] from it: «Ver todo» and, above it, «center»
  const NEAR_CORNERS = [[126, 60], [60, 112]];
  // where the ↻ may go, the best first: over «center», the other corners. [class, its box in a window of w x h]
  const REPEAT_SPOTS = [
    ["mg-column", (w, h2, size) => [w - 8 - size.wide, h2 - 156, w - 8, h2 - 112]],
    ["mg-left", (w, h2, size) => [8, h2 - 52, 8 + size.wide, h2 - 8]],
    ["mg-top", (w, h2, size) => [w - 8 - size.wide, size.top, w - 8, size.top + 44]],
    ["mg-top-left", (w, h2, size) => [8, size.top, 8 + size.wide, size.top + 44]],
  ];
  // the two shapes of «Ver resumen»: the px it takes across and, at the top of the window, how far down (the pill goes under the sign)
  const SUMMARY_SIZES = { redondo: { wide: 44, top: 8 }, pastilla: { wide: 136, top: 60 } };
  const RUN_WAIT_MS = 600;
  const RUN_MS = 2800;
  const SIGN_ROOM = 56;   // px at the top of the window that the sign of the run takes: the heads go under it
  const PARTY_HOP = 7;   // px
  const PARTY_MS = 900;   // the runners celebrate this long at the end of each stage they finish in the run
  const RUN_SLIDE_MS = 450;   // the slide to the free spot at the end
  const RUN_LEAST_KM = 0.05;
  const COPY_RETRY_MS = 300;   // a run waits for the fresh answer while a saved copy is on screen

  // ── pure geometry ──
  /** Seeded random numbers in [0, 1): the same seed gives the same map. */
  function seeded(seed) {
    let state = seed | 0;
    return () => {
      state = (state + 0x6d2b79f5) | 0;
      let t = Math.imul(state ^ (state >>> 15), 1 | state);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const seedOf = (text) => [...text].reduce((sum, char) => (Math.imul(sum, 31) + char.charCodeAt(0)) | 0, 7);

  /** Whether (x, y) is inside the polygon `points` ([[x, y], ...]). */
  function insidePolygon(points, x, y) {
    let inside = false;
    for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
      const [xi, yi] = points[i];
      const [xj, yj] = points[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  }

  /** `insidePolygon` made quick: the crossings of every `step` px row are worked out once, so a test is a short walk along one row.
   *  Exact except within `step` px of an edge. */
  function landTest(points, height, step = 2) {
    const rows = [];
    for (let row = 0; row <= Math.ceil(height / step); row++) {
      const y = (row + 0.5) * step;
      const cuts = [];
      for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
        const [xi, yi] = points[i];
        const [xj, yj] = points[j];
        if ((yi > y) !== (yj > y)) cuts.push(((xj - xi) * (y - yi)) / (yj - yi) + xi);
      }
      rows.push(cuts.sort((a, b) => a - b));
    }
    return (x, y) => {
      const cuts = rows[Math.min(rows.length - 1, Math.max(0, Math.floor(y / step)))];
      let inside = false;
      for (const cut of cuts) {
        if (cut > x) break;
        inside = !inside;
      }
      return inside;
    };
  }

  const overlaps = (a, b, gap = 0) => a[0] < b[2] + gap && a[2] > b[0] - gap && a[1] < b[3] + gap && a[3] > b[1] - gap;
  const moveBox = (box, dx, dy) => [box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy];
  const growBox = (box, dx, dy) => [box[0] - dx, box[1] - dy, box[2] + dx, box[3] + dy];
  const scaleBox = (box, k) => box.map((value) => value * k);

  /** Points along the polylines `lines`, one every `step` px. */
  function sampleLines(lines, step) {
    const points = [];
    lines.forEach((line) => line.slice(1).forEach((end, i) => {
      const start = line[i];
      const count = Math.max(1, Math.ceil(Math.hypot(end[0] - start[0], end[1] - start[1]) / step));
      for (let n = 0; n <= count; n++) {
        points.push([start[0] + ((end[0] - start[0]) * n) / count, start[1] + ((end[1] - start[1]) * n) / count]);
      }
    }));
    return points;
  }

  /** The indexes of the `items` ({sweep: [x0, y0, x1, y1]}) that touch the window `view` ({x, y, w, h}) grown by `margin` px. */
  function awakeIndexes(items, view, margin) {
    const window = [view.x - margin, view.y - margin, view.x + view.w + margin, view.y + view.h + margin];
    return items.flatMap((item, index) => (overlaps(item.sweep, window) ? [index] : []));
  }

  /** An index of boxes by cells of `INDEX_PX`: `near(box, gap)` runs `test` only on what shares a cell with the box, not on everything. */
  function createIndex() {
    const cells = new Map();
    const range = (low, high) => [Math.floor(low / INDEX_PX), Math.floor(high / INDEX_PX)];
    const add = (box, value) => {
      const [x0, x1] = range(box[0], box[2]);
      const [y0, y1] = range(box[1], box[3]);
      for (let x = x0; x <= x1; x++) {
        for (let y = y0; y <= y1; y++) {
          const key = x * 4096 + y;
          const cell = cells.get(key);
          if (cell) cell.push(value);
          else cells.set(key, [value]);
        }
      }
    };
    const some = (box, gap, test) => {
      const [x0, x1] = range(box[0] - gap, box[2] + gap);
      const [y0, y1] = range(box[1] - gap, box[3] + gap);
      for (let x = x0; x <= x1; x++) {
        for (let y = y0; y <= y1; y++) {
          const cell = cells.get(x * 4096 + y);
          if (cell && cell.some(test)) return true;
        }
      }
      return false;
    };
    return { add, some };
  }

  /** The planner of a map: what is already taken (boxes) and the points of the route. `free(box, gap)` says whether a new thing fits. */
  function createPlanner(routeLines) {
    const taken = [];
    const samples = sampleLines(routeLines, STEP_PX);
    const route = createIndex();
    const boxes = createIndex();
    samples.forEach((point) => route.add([point[0], point[1], point[0], point[1]], point));
    const onRoute = (box, gap) => route.some(box, gap,
      ([x, y]) => x > box[0] - gap && x < box[2] + gap && y > box[1] - gap && y < box[3] + gap);
    // `own` ("kind:id") is a thing that does not count: the place a name belongs to
    const free = (box, gap = 3, own = "") => !onRoute(box, gap)
      && !boxes.some(box, gap, (other) => overlaps(box, other.box, gap) && `${other.kind}:${other.id}` !== own);
    const add = (kind, id, box) => {
      const thing = { kind, id, box };
      taken.push(thing);
      boxes.add(box, thing);
    };
    return { taken, samples, free, add, onRoute };
  }

  /** The scale (px per degree) at which the places that end a stage are at least `STAGE_GAP_PX` from their nearest neighbour (three out of
   *  four of them): a trip whose stages end close together gets a bigger map, so the drawings of two places never crowd each other. */
  function spacedScale(stages, cosine, limit = 340) {
    const ends = stages.map((e) => e.pueblos[e.pueblos.length - 1]);
    const nearest = ends.map((end, i) => Math.min(...ends.filter((_, j) => j !== i)
      .map((other) => Math.hypot((end.lon - other.lon) * cosine, end.lat - other.lat))));
    const sorted = nearest.filter((gap) => gap > 0).sort((a, b) => a - b);
    const quarter = sorted.length ? Math.max(sorted[Math.floor(sorted.length / 4)], 1e-6) : 1;
    return Math.min(limit, STAGE_GAP_PX / quarter);
  }

  /** How close the map may come (times `scale`) so that from the middle of the longest leg of the stage under way (`stages`) one of its
   *  two ends still fits in the window together with the runner; no limit with none. The lines are a little longer than the
   *  straight leg: `LEG_SLACK`. */
  function longestLegZoom(stages, cosine, scale, frame, rooms = HOME_ROOMS) {
    const [placeRoom, runnerRoom] = rooms[rooms.length - 1];
    const room = [0, 1].map((axis) => Math.max(frame[axis] - placeRoom[axis] - runnerRoom[axis], 40));
    const legs = stages.flatMap((e) => e.pueblos.map((town, i) => [i ? e.pueblos[i - 1] : e.salida, town]));
    return Math.min(...legs.map(([from, to]) => {
      const half = [Math.abs(to.lon - from.lon) * cosine * scale / 2, Math.abs(to.lat - from.lat) * scale / 2];
      return LEG_SLACK * Math.min(room[0] / Math.max(half[0], 1), room[1] / Math.max(half[1], 1));
    }));
  }

  /** The coast of the data is cut at the edges of the box it was made in: a straight "coast" through the land. The vertices on such a cut
   *  (two or more in a row on the same edge) are pushed `FAR_PX` px outward, so the land goes on past the drawn world. */
  function openCut(coast, toXY) {
    const lons = coast.map((p) => p[0]);
    const lats = coast.map((p) => p[1]);
    const edges = [[0, Math.min(...lons), -1, 0], [0, Math.max(...lons), 1, 0],
      [1, Math.min(...lats), 0, 1], [1, Math.max(...lats), 0, -1]];
    const push = coast.map(() => [0, 0]);
    edges.forEach(([axis, value, dx, dy]) => coast.forEach((point, i) => {
      const next = coast[(i + 1) % coast.length];
      if (Math.abs(point[axis] - value) < 1e-6 && Math.abs(next[axis] - value) < 1e-6) {
        [i, (i + 1) % coast.length].forEach((k) => { push[k] = [push[k][0] + dx, push[k][1] + dy]; });
      }
    }));
    return coast.map((point, i) => {
      const [x, y] = toXY(point[0], point[1]);
      return [x + Math.sign(push[i][0]) * FAR_PX, y + Math.sign(push[i][1]) * FAR_PX];
    });
  }

  /** The part of the close map that can be reached: the middle of the window may go anywhere within `REACH_PX` of the route (and inside
   *  a circuit: no hole). `samples` = points of the route [[x, y]] in the world px; `frame` = the window. `project(x, y)` gives the nearest
   *  reachable point (the window slides along the edge); `wide(x, y)` says whether something there can be seen from a reachable middle. */
  function createReach(samples, world, frame, reachPx) {
    const [columns, rows] = [Math.ceil(world.w / CELL), Math.ceil(world.h / CELL)];
    const region = new Uint8Array(columns * rows);
    const cellsAround = Math.ceil(reachPx / CELL);
    samples.forEach(([x, y]) => {
      const [column, row] = [Math.floor(x / CELL), Math.floor(y / CELL)];
      for (let r = Math.max(0, row - cellsAround); r <= Math.min(rows - 1, row + cellsAround); r++) {
        for (let c = Math.max(0, column - cellsAround); c <= Math.min(columns - 1, column + cellsAround); c++) {
          if (Math.hypot((c + 0.5) * CELL - x, (r + 0.5) * CELL - y) <= reachPx) region[r * columns + c] = 1;
        }
      }
    });
    // inside a circuit the window may go too: what the outside cannot get to is filled
    const outside = new Uint8Array(columns * rows);
    const queue = [];
    const visit = (c, r) => {
      if (c < 0 || r < 0 || c >= columns || r >= rows || outside[r * columns + c] || region[r * columns + c]) return;
      outside[r * columns + c] = 1;
      queue.push([c, r]);
    };
    for (let c = 0; c < columns; c++) {
      visit(c, 0);
      visit(c, rows - 1);
    }
    for (let r = 0; r < rows; r++) {
      visit(0, r);
      visit(columns - 1, r);
    }
    while (queue.length) {
      const [c, r] = queue.pop();
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([dc, dr]) => visit(c + dc, r + dr));
    }
    outside.forEach((value, index) => {
      if (!value) region[index] = 1;
    });
    // what is seen from a reachable middle: the region grown by half the window (a box that slides)
    const [halfColumns, halfRows] = [Math.ceil(frame[0] / 2 / CELL), Math.ceil(frame[1] / 2 / CELL)];
    const grow = (mask, size, lines, half, along) => {
      const out = new Uint8Array(mask.length);
      for (let line = 0; line < lines; line++) {
        const index = (k) => (along === "row" ? line * columns + k : k * columns + line);
        const marks = [];
        for (let k = 0; k < size; k++) if (mask[index(k)]) marks.push(k);
        let m = 0;
        for (let k = 0; k < size; k++) {
          while (m < marks.length && marks[m] < k - half) m++;
          out[index(k)] = m < marks.length && marks[m] <= k + half ? 1 : 0;
        }
      }
      return out;
    };
    const wide = grow(grow(region, columns, rows, halfColumns, "row"), rows, columns, halfRows, "column");
    const cellAt = (x, y) => Math.floor(y / CELL) * columns + Math.floor(x / CELL);
    const inBounds = (x, y) => x >= 0 && y >= 0 && x < world.w && y < world.h;
    const inside = (x, y) => inBounds(x, y) && region[cellAt(x, y)] === 1;
    const seen = (x, y) => inBounds(x, y) && wide[cellAt(x, y)] === 1;
    const project = (x, y) => {
      if (inside(x, y)) return [x, y];
      let best = samples[0];
      let bestDistance = Infinity;
      samples.forEach((sample) => {
        const distance = Math.hypot(sample[0] - x, sample[1] - y);
        if (distance < bestDistance) { best = sample; bestDistance = distance; }
      });
      const share = Math.max(0, reachPx - 0.5) / Math.max(bestDistance, 1e-6);
      return share >= 1 ? [x, y] : [best[0] + (x - best[0]) * share, best[1] + (y - best[1]) * share];
    };
    const cells = [];
    region.forEach((value, index) => {
      if (value) cells.push([((index % columns) + 0.5) * CELL, (Math.floor(index / columns) + 0.5) * CELL]);
    });
    return { inside, seen, project, cells, area: wide.reduce((sum, value) => sum + value, 0) * CELL * CELL };
  }

  // ── the runners: who they are, the room they take and where they stand ──
  /** Who runs on the map: in a group the ones Python chose (`trip.peloton`), else the person. -> {lista, resto} (resto = «+N»). */
  function squadOf(trip, ops) {
    const chosen = trip.peloton ? trip.peloton.corredores.filter((q) => q.mapa) : [];
    if (!chosen.length) return { lista: [{ ...(ops.corredor || {}), yo: !ops.grupo }], resto: 0 };
    const lista = chosen.map((q) => ({ foto: q.foto, reloj: q.reloj, viste: q.viste, mascota: q.mascota, yo: !!q.yo,
      color: DIBUJOS.col(`g${q.color}`) }));
    return { lista, resto: trip.peloton.mas_mapa };
  }

  /** What the runners take from their feet (`box`), how much they are raised above their km and their scale, with `k` = `runnerScale`. */
  function runnerRoom(trip, k) {
    const size = RUNNER_SIZE * k;
    if (typeof CORREDOR === "undefined") return { box: scaleBox(RUNNER_BOX, k), raise: 0, size, bodies: scaleBox(RUNNER_BOX, k) };
    const { lista, resto } = squadOf(trip, {});
    const { x0, x1, y0, y1 } = CORREDOR.caja(lista.length, resto, size);
    const alone = CORREDOR.caja(lista.length, 0, size);   // without the «+N»: what the tail reaches
    return { box: [x0, y0, x1, y1], bodies: [alone.x0, y0, alone.x1, y1], raise: RUNNER_RAISE * size, size };
  }

  /** `HOME_ROOMS` with the room these runners need at their sides. */
  function roomsFor(trip) {
    const { box } = runnerRoom(trip, NEAR.runnerScale);
    const side = Math.max(-box[0], box[2]);
    return HOME_ROOMS.map(([place, [x, y]], i) => [place, [Math.max(x, side + (i ? 0 : 6)), y]]);
  }

  /** The spots around `point` where the still runners may stand (their feet, from the point), best first: above, then the sides. */
  function standSpots({ box: [x0, y0, x1, y1], raise }) {
    const above = [0, -raise];
    return [above, ...STAND_GAPS.flatMap((gap, ring) => {
      const [right, left, middle] = [gap - x0, -gap - x1, -(y0 + y1) / 2];
      const [up, down] = [-gap - y1, gap - y0];
      const sides = [[right, middle], [left, middle], [0, down], [right, up], [left, up], [right, down], [left, down]];
      return ring ? [...sides, [0, -raise - gap]] : sides;
    })];
  }

  /** The side the runners look at in km `km` of the stage `e`: 1 right, -1 left (where the route goes there). */
  const facingAt = (geo, e, km) => VIAJE_ORDEN.miraHacia(geo.curveOf(e), Math.min(km, e.km), (p) => geo.toXY(p[0], p[1]));

  /** Where the tail of the runners standing at `x`, `y` (from their point at 0,0) ends: on the nearest of them, at knee height or above. */
  function tailEnd({ bodies: [x0, y0, x1, y1], size }, x, y) {
    const inset = 14 * size;
    return [Math.max(x + x0 + inset, Math.min(0, x + x1 - inset)), Math.max(y + y0 + 30 * size, Math.min(0, y + y1 - 14 * size))];
  }

  /** Where the runners stand still at `point`: the first spot that covers no route, place or button and is inside `view`
   *  ([x0, y0, x1, y1], the window as it opens; `corners` = the boxes of its buttons). -> [dx, dy], or null (they stay above). */
  function standSpot(planner, point, room, view, corners) {
    const fits = ([dx, dy]) => {
      const box = moveBox(room.box, point[0] + dx, point[1] + dy);
      const inside = box[0] >= view[0] + STAND_MARGIN && box[1] >= view[1] + STAND_MARGIN && box[2] <= view[2] - STAND_MARGIN
        && box[3] <= view[3] - STAND_MARGIN;
      if (!inside || corners.some((corner) => overlaps(box, corner))) return false;
      if (planner.taken.some((thing) => overlaps(box, thing.box))) return false;
      const [endX, endY] = tailEnd(room, dx, dy);
      const tail = [0.2, 0.35, 0.5, 0.65, 0.8].map((share) => [point[0] + endX * share, point[1] + endY * share]);
      const drawn = planner.taken.filter((thing) => thing.kind !== "dot" && thing.kind !== "node");
      if (tail.some(([x, y]) => drawn.some(({ box: b }) => x > b[0] && x < b[2] && y > b[1] && y < b[3]))) return false;
      return !planner.samples.some(([x, y]) => x > box[0] && x < box[2] && y > box[1] && y < box[3]
        && Math.hypot(x - point[0], y - point[1]) > OWN_ROUTE_PX);
    };
    return standSpots(room).find(fits) || null;
  }

  const curveCache = new Map();   // the line of each stage: the same in every mode and on every repaint

  /** The world of a trip: the projection of lon/lat to px (the same scale on both axes), its size and a `land(x, y)` test. */
  function geometry(trip, scene, mode, frame) {
    const stages = trip.etapas;
    const lons = stages.flatMap((e) => [e.salida.lon, ...e.pueblos.map((p) => p.lon)]);
    const lats = stages.flatMap((e) => [e.salida.lat, ...e.pueblos.map((p) => p.lat)]);
    const [west, east, south, north] = [Math.min(...lons), Math.max(...lons), Math.min(...lats), Math.max(...lats)];
    const cosine = Math.cos((((south + north) / 2) * Math.PI) / 180);
    const spanX = Math.max((east - west) * cosine, 1e-6);
    const spanY = Math.max(north - south, 1e-6);
    const reserve = mode.reserve || 0;   // room kept free at the bottom for the buttons of the frame
    const fitted = Math.min((frame[0] - 2 * mode.pad) / spanX, (frame[1] - 2 * mode.pad - reserve) / spanY);
    const wideScale = mode.pxPerDegree ? Math.max(mode.pxPerDegree, spacedScale(stages, cosine, mode.maxScale)) : 0;
    const underWay = stages.filter((e) => e.id === trip.ruta_actual);
    const zoom = mode.pxPerDegree ? Math.min(mode.zoom, longestLegZoom(underWay, cosine, wideScale, frame, roomsFor(trip))) : 1;
    const scale = mode.pxPerDegree ? zoom * wideScale
      : Math.min(fitted, mode.maxScale || Infinity);
    // the line of a stage: curved, on land where it can be (the same for the same stage in every mode)
    const coastLL = trip.mapa.costa;
    const islandsLL = scene.islands || [];
    const lakesLL = scene.lakes || [];
    const landLL = (lon, lat) => [coastLL, ...islandsLL].some((outline) => insidePolygon(outline, lon, lat))
      && !lakesLL.some((outline) => insidePolygon(outline, lon, lat));
    const curveOf = (e) => {
      const at = (p) => `${p.lon},${p.lat},${p.km}`;
      const key = `${trip.pais}|${e.id}|${at(e.salida)}|${e.pueblos.map(at).join("|")}`;
      if (!curveCache.has(key)) curveCache.set(key, VIAJE_ORDEN.lineaDe(e, landLL));
      return curveCache.get(key);
    };
    let origin;
    let world;
    let reach = null;
    if (mode.band) {
      const reachPx = REACH_PX * zoom;
      // the close map: the world is the band around the route and its places, plus half a window on every side
      const base = (lon, lat) => [(lon - west) * cosine * scale, (north - lat) * scale];
      const samples0 = sampleLines(stages.map((e) => curveOf(e).map((p) => base(p[0], p[1]))), REACH_STEP);
      const xs = samples0.map((p) => p[0]);
      const ys = samples0.map((p) => p[1]);
      const [x0, y0] = [Math.min(...xs) - reachPx - frame[0] / 2, Math.min(...ys) - reachPx - frame[1] / 2];
      const [x1, y1] = [Math.max(...xs) + reachPx + frame[0] / 2, Math.max(...ys) + reachPx + frame[1] / 2];
      origin = [-x0, -y0];
      world = { w: Math.ceil(x1 - x0), h: Math.ceil(y1 - y0) };
      reach = createReach(samples0.map(([x, y]) => [x - x0, y - y0]), world, frame, reachPx);
    } else {
      // the whole view is exactly the frame, with the drawing centered in it
      origin = [(frame[0] - spanX * scale) / 2, (frame[1] - reserve - spanY * scale) / 2];
      world = { w: Math.round(frame[0]), h: Math.round(frame[1]) };
    }
    const toXY = (lon, lat) => [(lon - west) * cosine * scale + origin[0], (north - lat) * scale + origin[1]];
    const coast = openCut(coastLL, toXY);
    // islands are land of their own (the scene gives their outlines as lon/lat)
    const islands = islandsLL.map((outline) => outline.map(([lon, lat]) => toXY(lon, lat)));
    // lakes and inland seas are water inside the land
    const lakes = lakesLL.map((outline) => outline.map(([lon, lat]) => toXY(lon, lat)));
    const tests = [coast, ...islands].map((outline) => landTest(outline, world.h));
    const lakeTests = lakes.map((outline) => landTest(outline, world.h));
    const land = (x, y) => tests.some((inside) => inside(x, y)) && !lakeTests.some((inside) => inside(x, y));
    // the real distance (km) from a lon/lat to the nearest coast of the data (not px: at this scale 10 px are 30 km)
    const coastKm = (lon, lat) => {
      const kx = Math.cos((lat * Math.PI) / 180) * KM_PER_DEGREE;
      let best = Infinity;
      [coastLL, ...islandsLL].forEach((outline) => {
        for (let i = 0; i < outline.length; i++) {
          const next = outline[(i + 1) % outline.length];
          const [ax, ay] = [(outline[i][0] - lon) * kx, (outline[i][1] - lat) * KM_PER_DEGREE];
          const [bx, by] = [(next[0] - lon) * kx, (next[1] - lat) * KM_PER_DEGREE];
          const [dx, dy] = [bx - ax, by - ay];
          const share = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
          best = Math.min(best, Math.hypot(ax + dx * share, ay + dy * share));
        }
      });
      return best;
    };
    return { toXY, world, coast, islands, lakes, land, scale, zoom, curveOf, reach, coastKm };
  }

  /** The drawing `name` of a scene: its own, else the one of the classic map of mapa_vida.js (its resting box is the room it takes). */
  function artOf(scene, name) {
    if (scene.drawings[name]) return scene.drawings[name];
    const classic = typeof MAPA_VIDA !== "undefined" ? MAPA_VIDA.drawings[name] : null;
    return classic ? { box: classic.rest, art: classic.art } : null;
  }

  /** The place for something of `box` (relative to its base at 0,0) near (x, y): the first of `offsets` where it is free. */
  function findSpot(planner, box, x, y, offsets, accept = () => true, gap = 3) {
    for (const [dx, dy] of offsets) {
      const placed = moveBox(box, x + dx, y + dy);
      if (accept(placed, x + dx, y + dy) && planner.free(placed, gap)) return { x: x + dx, y: y + dy, box: placed };
    }
    return null;
  }

  /** Around (x, y): rings of 8 directions, the nearest first. */
  function ringOffsets(distances) {
    const directions = [[1, 0], [-1, 0], [0, -1], [0, 1], [0.7, -0.7], [-0.7, -0.7], [0.7, 0.7], [-0.7, 0.7],
      [0.92, -0.38], [-0.92, -0.38], [0.92, 0.38], [-0.92, 0.38], [0.38, -0.92], [-0.38, -0.92], [0.38, 0.92], [-0.38, 0.92]];
    return distances.flatMap((d) => directions.map(([dx, dy]) => [dx * d, dy * d]));
  }

  // ── the names: every one touches its own place ──
  const NAME_GAPS = [2, 5, 8, 10];   // px between a name and the edge of its place
  const LEADER_GAPS = [16, 22, 28];   // when none touches: the name stands this far and a thin line says whose it is
  const LAST_GAPS = [36, 46, 60];   // the very last resort for a place (a town is left without a name instead)
  // a name of a place may be this much nearer to a small town than to its own place (the place is named first and wins)
  const TOWN_SLACK = 6;
  const LINE_RATIO = 1.1;   // height of a line of a name, in font sizes
  const CHAR_RATIO = 0.64;   // width of a character, in font sizes (bold)
  const LONG_NAME = 13;   // a name longer than this goes on two lines

  /** The lines a name is written on: one, or two when it is long and has a space (split near the middle). */
  function nameLines(text) {
    const spaces = [...text].flatMap((c, i) => (c === " " ? [i] : []));
    if (text.length <= LONG_NAME || !spaces.length) return [text];
    const cut = spaces.reduce((best, i) => (Math.abs(i - text.length / 2) < Math.abs(best - text.length / 2) ? i : best));
    return [text.slice(0, cut), text.slice(cut + 1)];
  }

  /** Where a name of size [w, h] can stand around a point, nearest and most natural first, `distance` px from the point:
   *  beside it, above, below, on the four diagonals, then beside it shifted up or down. */
  function nameSpots(point, [w, h], distance) {
    const [x, y, q] = [point.x, point.y, distance * 0.7071];
    const box = (x0, y0) => [x0, y0, x0 + w, y0 + h];
    const spots = [box(x + distance, y - h / 2), box(x - distance - w, y - h / 2), box(x - w / 2, y - distance - h),
      box(x - w / 2, y + distance), box(x + q, y - q - h), box(x - q - w, y - q - h), box(x + q, y + q), box(x - q - w, y + q)];
    [-0.45, 0.45].forEach((shift) => {   // shifted, but still facing the point (so it still touches it)
      spots.push(box(x + distance, y - h / 2 + shift * h), box(x - distance - w, y - h / 2 + shift * h));
      const across = shift * w;
      spots.push(box(x - w / 2 + across, y - distance - h), box(x - w / 2 + across, y + distance));
    });
    return spots;
  }

  /** Farther away there are more spots: all around the point, every 22.5 degrees. */
  function nameRing(point, [w, h], distance) {
    return Array.from({ length: 16 }, (_, i) => {
      const [cosine, sine] = [Math.cos((i * Math.PI) / 8), Math.sin((i * Math.PI) / 8)];
      const x0 = point.x + cosine * distance - (cosine > 0.25 ? 0 : cosine < -0.25 ? w : w / 2);
      const y0 = point.y + sine * distance - (sine > 0.25 ? 0 : sine < -0.25 ? h : h / 2);
      return [x0, y0, x0 + w, y0 + h];
    });
  }

  /** The distance from a point to a box (0 when inside). */
  const distanceToBox = (box, x, y) => Math.hypot(Math.max(box[0] - x, 0, x - box[2]), Math.max(box[1] - y, 0, y - box[3]));

  /** The thin line from a place to its name: [x1, y1, x2, y2]. */
  const leaderPath = (line) => sv("path", { d: `M${line[0].toFixed(1)} ${line[1].toFixed(1)}L${line[2].toFixed(1)} ${line[3].toFixed(1)}`,
    stroke: "var(--ink)", "stroke-width": 1, opacity: 0.6 });

  /** The text of a name (one `<tspan>` per line), with the same look as the ones VIAJE_ORDEN places. */
  function nameText(name) {
    const line = name.size * LINE_RATIO;
    const text = sv("text", { "text-anchor": "middle", "font-size": name.size, "font-weight": name.strong ? 700 : 400, fill: "var(--ink)",
      stroke: "var(--page)", "stroke-width": 3, "paint-order": "stroke", "stroke-linejoin": "round", "aria-hidden": "true" });
    const centerX = ((name.box[0] + name.box[2]) / 2).toFixed(1);
    name.lines.forEach((words, i) => {
      text.append(sv("tspan", { x: centerX, y: (name.box[1] + i * line + name.size * 0.88).toFixed(1) }, words));
    });
    return text;
  }

  /** Where the base of the drawing of a place may stand so that it touches the place (a dot of radius `radius` at 0,0), the best first:
   *  above it as a flag on its pole, above to a side, at its sides, below. `box` = what the drawing takes from its base. */
  function touchSpots([x0, y0, x1, y1], radius) {
    const [centre, up, down] = [-(x0 + x1) / 2, -radius - y1, radius - y0];
    const [right, left] = [radius - x0, -radius - x1];
    const quarter = (x1 - x0) / 4;
    const level = radius * 0.6 - y1;   // standing on the same ground as the dot
    const middle = -(y0 + y1) / 2;
    return [[centre, up], [centre + quarter, up], [centre - quarter, up], [-x0, up], [-x1, up], [right, level], [left, level],
      [right, middle], [left, middle], [centre, down], [centre + quarter, down], [centre - quarter, down], [-x0, down], [-x1, down],
      [right, -radius * 0.6 - y0], [left, -radius * 0.6 - y0]];
  }

  /** Whether a thin line [x1, y1, x2, y2] from the thing `own` crosses another name, button or dot. */
  function leaderCrosses(planner, line, own) {
    const along = Array.from({ length: 24 }, (_, n) => {
      const share = (n + 1) / 25;
      return [line[0] + (line[2] - line[0]) * share, line[1] + (line[3] - line[1]) * share];
    });
    const inside = (t, [x, y]) => x > t.box[0] && x < t.box[2] && y > t.box[1] && y < t.box[3];
    // no name (the place's own included) nor the runners are crossed; only its own button or dot (where the line starts) does not count
    const blocks = (t) => t.kind === "label" || t.kind === "runner" || ((t.kind === "node" || t.kind === "dot") && t.id !== own);
    return planner.taken.some((t) => blocks(t) && along.some((point) => inside(t, point)));
  }

  /** A thin line is room taken too (small boxes along it): nothing placed after it stands on it. */
  function reserveLeader(planner, id, line) {
    [0.15, 0.3, 0.45, 0.6, 0.75, 0.88].forEach((share) => {
      const [px, py] = [line[0] + (line[2] - line[0]) * share, line[1] + (line[3] - line[1]) * share];
      planner.add("leader", id, [px - 3, py - 3, px + 3, py + 3]);
    });
  }

  /** The names of every place of a map: `points` = [{id, x, y, r, text, size, strong}] (the places first, the towns after).
   *  Each name stands touching its own place (at most `NAME_GAPS` px from its edge) and nearer to it than to any other; only when no spot
   *  touches it stands farther with a thin line that crosses no other name or button. Returns {names, dropped}:
   *  the towns that fit nowhere are `dropped`. */
  function placeAllNames(planner, points, accept, wanted) {
    const names = [];
    const dropped = [];
    const crossesAnother = (line, own) => leaderCrosses(planner, line, own);
    const gap = (box, other) => distanceToBox(box, other.x, other.y) - other.r;
    const sizesOf = (point) => {
      const variants = nameLines(point.text);
      return (variants.length > 1 ? [variants, [point.text]] : [variants]).map((lines) => ({ lines,
        box: [Math.max(...lines.map((l) => l.length)) * point.size * CHAR_RATIO, lines.length * point.size * LINE_RATIO] }));
    };
    // every spot a name may take, the best first: touching its place, then with a thin line, then (places only) the farthest
    const candidatesOf = (point) => {
      const rings = [[NAME_GAPS, false], [LEADER_GAPS, true], ...(point.strong || point.underWay ? [[LAST_GAPS, true]] : [])];
      return rings.flatMap(([gaps, withLeader], ringIndex) => gaps.flatMap((extra) => sizesOf(point).flatMap((variant) => {
        const distance = point.r + extra;
        return [...nameSpots(point, variant.box, distance), ...nameRing(point, variant.box, distance)].map((box) => {
          const end = [Math.max(box[0], Math.min(box[2], point.x)), Math.max(box[1], Math.min(box[3], point.y))];
          return { box, lines: variant.lines, leader: withLeader ? [point.x, point.y, end[0], end[1]] : null, far: ringIndex === 2 };
        });
      })));
    };
    const fits = (point, candidate) => accept(candidate.box)
      && planner.free(candidate.box, 0, `${point.kind}:${point.id}`)
      && !planner.taken.some((t) => t.kind === "label" && overlaps(candidate.box, t.box, 1))
      && (candidate.far || points.every((other) => other === point
        || gap(candidate.box, point) <= gap(candidate.box, other) + (point.strong && !other.strong ? TOWN_SLACK : 0)))
      && (!candidate.leader || !crossesAnother(candidate.leader, point.id));
    // the places that have the fewest spots choose first (a place at the edge of the map must not be left without one)
    const options = points.filter(wanted).map((point) => ({ point, candidates: candidatesOf(point) }));
    const touching = (option) => option.candidates.filter((c) => !c.leader && fits(option.point, c)).length;
    const order = [...options.filter((o) => o.point.strong), ...options.filter((o) => !o.point.strong)]
      .map((option) => ({ option, room: touching(option) }));
    const ranked = [...order.filter((o) => o.option.point.strong).sort((a, b) => a.room - b.room),
      ...order.filter((o) => !o.option.point.strong).sort((a, b) => a.room - b.room)];
    ranked.forEach(({ option: { point, candidates } }) => {
      const chosen = candidates.find((candidate) => fits(point, candidate));
      if (!chosen) {
        if (!point.strong) dropped.push(point.text);
        return;
      }
      const name = { ...chosen, id: point.id, kind: point.kind, text: point.text, size: point.size, strong: point.strong };
      names.push(name);
      planner.add("label", point.id, name.box);
      if (name.leader) reserveLeader(planner, point.id, name.leader);
    });
    return { names, dropped };
  }

  // ── the plan: where every thing goes (no DOM except the names) ──
  /** Everything the map of `mode` has and where it goes. `frame` = [width, height] of the box in px. The drawing of a place touches its
   *  dot, so it goes before everything else; where that leaves a place without its drawing or a name far from it, other orders are tried
   *  and the one that leaves the most standing wins. */
  function plan(trip, scene, mode, frame) {
    const cost = (built) => built.missing * 100 + built.labels.reduce((sum, l) => sum + (l.far ? 60 : l.leader ? 25 : 0), 0)
      + built.dropped.length * 12 + built.unnamed * 200 + built.lacking * 2
      + (built.stand && !built.stand.free ? 15 : 0);
    const geo = geometry(trip, scene, mode, frame);   // the same for every order tried
    const orders = [{}, { smaller: 0.76 }, { townsFirst: true }, { townsFirst: true, smaller: 0.76 },
      { runnersLast: true, townsFirst: true }, { runnersLast: true, townsFirst: true, smaller: 0.76 }, { namesFirst: true },
      { townsFirst: true, smaller: 0.55 }];
    let best = null;
    for (const order of orders) {
      const next = planOnce(trip, scene, mode, frame, geo, order);
      if (!best || cost(next) < cost(best)) best = next;
      if (cost(best) < 12 && !best.labels.some((l) => l.leader)) break;
    }
    return best.decorate();
  }

  function planOnce(trip, scene, mode, frame, geo, order) {
    const { smaller = 1, townsFirst = false, namesFirst = false, runnersLast = false } = order;
    const inWorld = (box) => box[0] >= 0 && box[1] >= 0 && box[2] <= geo.world.w && box[3] <= geo.world.h;
    const k = mode.drawScale;
    const stages = trip.etapas;
    const random = seeded(seedOf(`${trip.pais}-${mode.name}${trip.pieza === undefined ? "" : trip.pieza}`));
    const lines = stages.map((e) => geo.curveOf(e).map((p) => geo.toXY(p[0], p[1])));
    const planner = createPlanner(lines);
    // `mode.only`: the road ahead and the towns of those stages alone (and the trail of what is done)
    const shown = (e) => !mode.only || [].concat(mode.only).includes(e.id);
    const out = { mode: mode.name, geo, k, lines, planner, shown, runnerK: mode.runnerScale || k };
    ["stagePlaces", "towns", "nodes", "decor", "living", "ripples", "labels"].forEach((name) => { out[name] = []; });

    // the buttons and dots first: nothing is ever drawn on them (nor on «Acercar», bottom right of the whole view)
    if (mode.name === "far") {
      const [boxW, boxH] = CONTROL_BOX;
      planner.add("control", "acercar", [frame[0] - boxW, frame[1] - boxH, frame[0], frame[1]]);
    }
    const start = geo.toXY(stages[0].salida.lon, stages[0].salida.lat);
    const closes = ((last) => last.id === stages[0].salida.id)(stages[stages.length - 1].pueblos.slice(-1)[0]);
    planner.add("dot", "start", [start[0] - 8, start[1] - 8, start[0] + 8, start[1] + 8]);
    stages.forEach((e) => {
      const end = e.pueblos[e.pueblos.length - 1];
      const [x, y] = geo.toXY(end.lon, end.lat);
      const r = (e.meta ? 9 : 7) + 4;
      out.nodes.push({ id: e.id, x, y, r, stage: e, place: end });
      planner.add("node", e.id, [x - r, y - r, x + r, y + r]);
      e.pueblos.slice(0, -1).forEach((town) => {
        const [tx, ty] = geo.toXY(town.lon, town.lat);
        planner.add("dot", town.id, [tx - 6, ty - 6, tx + 6, ty + 6]);
      });
    });

    // the runners, at the km of the stage under way
    const here = stages.find((e) => e.id === trip.ruta_actual);
    const walkedLine = here ? VIAJE_ORDEN.hastaKm(geo.curveOf(here), Math.min(here.km_hechos, here.km)) : null;
    out.runner = walkedLine ? geo.toXY(...walkedLine.slice(-1)[0].slice(0, 2)) : null;

    // the places with a name in this map: what the window looks for when it opens (`homeView`)
    out.places = [...out.nodes.map((n) => [n.x, n.y]), start,
      ...stages.filter(shown).flatMap((e) => e.pueblos.slice(0, -1).map((town) => geo.toXY(town.lon, town.lat)))];
    out.rooms = roomsFor(trip);
    out.facing = here ? facingAt(geo, here, here.km_hechos) : 1;
    // the drawings of the places go first, then the runners, the names, the living things and the plants
    const shortOf = (place) => (scene.short && scene.short[place.id] ? T(scene.short[place.id]) : place.nombre);
    const namePoints = out.nodes.map((n) => ({ id: n.id, kind: "node", x: n.x, y: n.y, r: n.r - 3, text: shortOf(n.place), size: mode.label,
      strong: true }));
    if (!closes) {
      const startLabel = stages[0].salida.nombre;
      namePoints.push({ id: "start", kind: "dot", x: start[0], y: start[1], r: 7, text: startLabel, size: mode.label, strong: true });
    }
    if (mode.townNames) {
      stages.filter(shown).forEach((e) => e.pueblos.slice(0, -1).forEach((town) => {
        const [tx, ty] = geo.toXY(town.lon, town.lat);
        namePoints.push({ id: town.id, kind: "dot", x: tx, y: ty, r: 6, text: town.nombre, size: mode.townLabel, strong: false,
          underWay: e.id === trip.ruta_actual });
      }));
    }
    out.dropped = [];
    out.scratch = sv("svg", {});
    // the buttons over the corner of the window as it opens («Ver completo», «center») hide a name under them: no name goes there
    const buttonCorners = () => {
      if (mode.name !== "near" || !out.runner || !geo.reach) return [];
      const middle = geo.reach.project(...homeView(out, frame));
      const view = [middle[0] - frame[0] / 2, middle[1] - frame[1] / 2, middle[0] + frame[0] / 2, middle[1] + frame[1] / 2];
      return NEAR_CORNERS.map(([w, h2]) => [view[2] - w, view[3] - h2, view[2], view[3]]);
    };
    let cornersOfButtons = null;
    const outsideButtons = (box) => {
      cornersOfButtons = cornersOfButtons || buttonCorners();
      return inWorld(box) && !cornersOfButtons.some((corner) => overlaps(box, corner));
    };
    const nameThem = (wanted) => {
      const placed = placeAllNames(planner, namePoints, outsideButtons, wanted);
      out.dropped.push(...placed.dropped);
      placed.names.filter((name) => name.leader).forEach(({ leader }) => out.scratch.append(leaderPath(leader)));
      out.scratch.append(...placed.names.map(nameText));
      placed.names.forEach(({ id, text, box, leader, far }) => out.labels.push({ id, text, box, leader: !!leader, far }));
    };

    // the drawing of each place (the end of every stage and the start) touches its button and is never on the route
    const lastTown = (e) => e.pueblos[e.pueblos.length - 1];
    const placeSpots = stages.map((e) => ({ id: e.id, name: lastTown(e).dibujo, anchor: out.nodes.find((n) => n.id === e.id),
      lonLat: [lastTown(e).lon, lastTown(e).lat] }));
    // how far the nearest sea is from a point (px, at this scale): an inland place has none within `COAST_SEARCH`
    const seaDistance = (x, y) => {
      for (let radius = 3; radius <= COAST_SEARCH; radius += 3) {
        const angles = Array.from({ length: 16 }, (_, i) => (i * Math.PI) / 8);
        const wet = angles.some((a) => !geo.land(x + Math.cos(a) * radius, y + Math.sin(a) * radius));
        if (wet) return radius;
      }
      return Infinity;
    };
    // the whole drawing (its middle 70 %) stands on land: nine points
    const landPoints = (box) => {
      const [w, h2] = [box[2] - box[0], box[3] - box[1]];
      return [0.15, 0.5, 0.85].flatMap((u) => [0.15, 0.5, 0.85].map((v) => geo.land(box[0] + w * u, box[1] + h2 * v) ? 1 : 0));
    };
    const wholeOnLand = (box) => landPoints(box).every(Boolean);
    // a place that is a little inland but close to the sea (a narrow peninsula) may overhang the water with a corner: six points of nine
    const mostlyOnLand = (box) => landPoints(box).reduce((a, b) => a + b, 0) >= 6 && landPoints(box)[4] === 1;
    // land only first; a place near the sea may then hang a corner over it; one that is not really on the coast never stands over water:
    // with no room on land its drawing is left out of that mode
    const passesOf = (sea, coastal) => {
      if (coastal) return [true, false];
      return [true, ...(sea <= NEAR_SEA_PX ? [null] : [])];
    };
    const townSpots = stages.filter(shown).flatMap((e) => e.pueblos.slice(0, -1).map((town) => {
      const [x, y] = geo.toXY(town.lon, town.lat);
      return { id: town.id, name: town.dibujo || "pueblo", x, y, lonLat: [town.lon, town.lat] };
    }));
    const everyDot = [...out.nodes.map((n) => [n.x, n.y]), start,
      ...stages.flatMap((e) => e.pueblos.slice(0, -1).map((town) => geo.toXY(town.lon, town.lat)))];
    /** The place of a drawing of `name` that touches its own dot (`own` = "kind:id", at `anchor`, of radius `radius`) and nothing else:
     *  smaller where there is no room, null where it cannot touch. -> {x, y, box, k, shrink} */
    const touching = (own, name, anchor, radius, scale, shrinks, lonLat) => {
      const coastal = geo.coastKm(lonLat[0], lonLat[1]) <= COAST_KM;   // only a place really on the coast may hang a drawing over the water
      const others = everyDot.filter(([cx, cy]) => Math.hypot(cx - anchor[0], cy - anchor[1]) > 1);
      const itsOwn = (box) => others.every(([cx, cy]) => distanceToBox(box, cx, cy) > radius + 2 * TOUCH_PX + 1);
      const crosses = (box) => planner.samples.some(([x, y]) => x > box[0] && x < box[2] && y > box[1] && y < box[3]
        && Math.hypot(x - anchor[0], y - anchor[1]) > radius + 5);
      const fits = (box) => inWorld(box) && itsOwn(box) && !crosses(box)
        && !planner.taken.some((thing) => `${thing.kind}:${thing.id}` !== own && overlaps(box, thing.box, 1));
      for (const landOnly of passesOf(seaDistance(anchor[0], anchor[1]), coastal)) {
        const onLandEnough = (box) => landOnly === false || (landOnly === null ? mostlyOnLand(box) : wholeOnLand(box));
        for (const shrink of shrinks) {
          const size = scale * shrink;
          const room = scaleBox(DIBUJOS.boxOf(name), size);
          for (const [dx, dy] of touchSpots(room, radius + TOUCH_PX)) {
            const box = moveBox(room, anchor[0] + dx, anchor[1] + dy);
            if (fits(box) && onLandEnough(box)) return { x: anchor[0] + dx, y: anchor[1] + dy, box, k: size, shrink };
          }
        }
      }
      return null;
    };
    const placeDrawing = (own, id, name, anchor, radius, lonLat) => {
      const shrinks = DRAWING_SHRINKS.filter((share) => share <= smaller);
      const spot = touching(own, name, anchor, radius, mode.placeScale || k, shrinks, lonLat);
      if (!spot) return;
      planner.add("place", id, spot.box);
      out.stagePlaces.push({ id, name, ...spot, anchor, radius });
    };
    // the crowded places choose first (a place with a neighbour close by has the least room)
    const crowding = (anchor) => Math.min(...out.nodes.filter((n) => n !== anchor).map((n) => Math.hypot(n.x - anchor.x, n.y - anchor.y)));
    const crowdedFirst = [...placeSpots].sort((a, b) => crowding(a.anchor) - crowding(b.anchor));
    const drawPlaces = () => {
      crowdedFirst.forEach(({ id, name, anchor, lonLat }) => {
        placeDrawing(`node:${id}`, id, name, [anchor.x, anchor.y], anchor.r - 3, lonLat);
      });
      const { dibujo, lon, lat } = stages[0].salida;
      if (dibujo && !closes) placeDrawing("dot:start", "start", dibujo, start, 6, [lon, lat]);
    };
    // where the runners stand gives way to the places
    const standRunners = () => {
      if (out.runner) {
        const room = runnerRoom(trip, mode.runnerScale || k);
        const near = mode.name === "near";
        const middle = near ? geo.reach.project(...homeView(out, frame)) : [geo.world.w / 2, geo.world.h / 2];
        const [halfW, halfH] = [frame[0] / 2, frame[1] / 2];
        const view = [middle[0] - halfW, middle[1] - halfH, middle[0] + halfW, middle[1] + halfH];
        const corners = near ? NEAR_CORNERS.map(([w, h2]) => [view[2] - w, view[3] - h2, view[2], view[3]]) : [];
        const spot = standSpot(planner, out.runner, room, view, corners);
        const [dx, dy] = spot || [0, -room.raise];
        out.stand = { ...room, dx, dy, free: !!spot, aside: !!spot && (dx !== 0 || dy !== -room.raise) };
        planner.add("runner", "runner", moveBox(room.box, out.runner[0] + dx, out.runner[1] + dy));   // no name takes it
        const [endX, endY] = tailEnd(room, dx, dy);
        if (out.stand.aside) reserveLeader(planner, "tail", [out.runner[0], out.runner[1], out.runner[0] + endX, out.runner[1] + endY]);
      }
    };
    // the small drawing of a town touches its dot too; the ones that cannot are left out
    const drawTowns = () => townSpots.forEach(({ id, name, x, y, lonLat }) => {
      const spot = touching(`dot:${id}`, name, [x, y], 5, TOWN_SCALE * (mode.placeScale || k), TOWN_SHRINKS, lonLat);
      if (!spot) return;
      planner.add("town", id, spot.box);
      out.towns.push({ id, name, ...spot, anchor: [x, y], radius: 5 });
    });
    if (namesFirst) nameThem((point) => point.strong);
    drawPlaces();
    if (!runnersLast) standRunners();
    if (!namesFirst) nameThem((point) => point.strong);
    if (townsFirst) nameThem((point) => !point.strong);
    if (runnersLast) standRunners();
    drawTowns();
    if (!townsFirst) nameThem((point) => !point.strong);
    out.missing = stages.length + (closes || !stages[0].salida.dibujo ? 0 : 1) - out.stagePlaces.length;
    out.unnamed = namePoints.filter((point) => point.strong && !out.labels.some((l) => l.id === point.id)).length;
    out.lacking = townSpots.length - out.towns.length + out.stagePlaces.reduce((sum, p) => sum + (1 - p.shrink), 0);

    // what fills the rest is only worked out for the order that is kept
    out.decorate = () => {
      // a building of the scenery stands clear of every place and of the route, and is smaller: nobody takes it for the city
      const isBuilding = (name) => (scene.buildings || []).includes(name);
      const [clearPlace, clearRoute] = BUILDING_CLEAR[mode.name];
      const stoodClear = (box) => !planner.onRoute(box, clearRoute) && everyDot.every(([x, y]) => distanceToBox(box, x, y) >= clearPlace);

      // what lives: each in its own habitat, with the room its movement takes
      const isSea = (box) => [[box[0], box[1]], [box[2], box[1]], [box[0], box[3]], [box[2], box[3]], [(box[0] + box[2]) / 2, box[3]]]
        .every(([px, py]) => !geo.land(px, py));
      const isLand = (box) => [[box[0], box[3]], [box[2], box[3]], [(box[0] + box[2]) / 2, box[3]]].every(([px, py]) => geo.land(px, py));
      // the close map builds only what can be seen from a reachable middle of the window (nothing in the corners nobody gets to)
      const reachable = geo.reach;
      const seen = (box) => !reachable || [[box[0], box[1]], [box[2], box[1]], [box[0], box[3]], [box[2], box[3]],
        [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]].every(([x, y]) => reachable.seen(x, y));
      // a thing whose place is in an unreachable corner is brought to the nearest reachable place of its habitat (none is lost)
      const brought = (x, y, domain) => {
        if (!reachable || reachable.seen(x, y)) return [x, y];
        let best = [x, y];
        let bestDistance = Infinity;
        reachable.cells.forEach(([cx, cy]) => {
          const distance = Math.hypot(cx - x, cy - y);
          const inHabitat = domain === "land" ? geo.land(cx, cy) : !geo.land(cx, cy);
          if (distance < bestDistance && inHabitat) {
            best = [cx, cy];
            bestDistance = distance;
          }
        });
        return best;
      };
      (scene.living || []).forEach((thing) => {
        if ((thing.far === false && mode.name === "far") || (thing.piece === false && mode.piece)) return;
        const art = artOf(scene, thing.draw);
        const [px, py] = brought(...geo.toXY(thing.at[0], thing.at[1]), thing.domain);
        // a piece shows only what is in it (a thing of another piece is not pulled in from outside the frame)
        if (mode.piece && !inWorld(growBox([px, py, px, py], PIECE_MARGIN, PIECE_MARGIN))) return;
        // what flies only needs its resting place on the water: it crosses the coast; the rest stays inside its habitat
        const homeOf = (where, x, y) => (thing.domain === "land" ? isLand(where) && geo.land(x, y) : isSea(where) && !geo.land(x, y));
        // the whole view is small: they travel less; where there is no room they travel less, and then are drawn smaller
        let found = null;
        for (const [share, shrink] of FIT_STEPS) {
          const building = isBuilding(thing.draw);
          const size = (thing.size || 1) * k * shrink * (building ? BUILDING_SIZE : 1);
          const rest = scaleBox(art.box, size);
          const reachK = k * (mode.reach || 1) * share;
          const reach = scaleBox(thing.reach || [0, 0, 0, 0], reachK);
          const sweep = [rest[0] - reach[0], rest[1] - reach[1], rest[2] + reach[2], rest[3] + reach[3]];
          const accept = (box, x, y) => inWorld(box) && seen(box) && (!building || stoodClear(box))
            && homeOf(thing.move === "fly" ? moveBox(rest, x, y) : box, x, y);
          const rings = thing.tied && mode.name !== "near" ? TIED_RINGS : building ? BUILDING_RINGS : LIVING_RINGS;
          const spot = findSpot(planner, sweep, px, py, [[0, 0], ...ringOffsets(rings)], accept, 4);
          if (spot) {
            found = { spot, reachK, size, rest };
            break;
          }
        }
        if (!found) return;
        // the close map leaves out what would end up far from where it lives (a sea that cannot be reached): it is in the whole view
        const away = Math.hypot(found.spot.x - geo.toXY(...thing.at)[0], found.spot.y - geo.toXY(...thing.at)[1]);
        if (mode.name === "near" && away > HABITAT_PX * geo.zoom) return;
        const { spot, reachK, size, rest } = found;
        planner.add("living", thing.id, spot.box);
        out.living.push({ thing, x: spot.x, y: spot.y, k: size, reachK, box: moveBox(rest, spot.x, spot.y), sweep: spot.box });
      });

      // plants: by habitat, on land, in what the animals left free
      (scene.land || []).forEach((habitat) => {
        const art = artOf(scene, habitat.draw);
        let [x0, y0] = geo.toXY(habitat.area[0], habitat.area[3]);
        let [x1, y1] = geo.toXY(habitat.area[2], habitat.area[1]);
        // a bigger map has more room for plants
        let density = mode.name === "near" ? (geo.scale / geo.zoom / NEAR.pxPerDegree) ** 2 * geo.zoom : 0.4;
        if (mode.piece) {   // only the part of the habitat inside the frame, with the density of the close view
          const [cx0, cy0, cx1, cy1] = [Math.max(x0, 0), Math.max(y0, 0), Math.min(x1, geo.world.w), Math.min(y1, geo.world.h)];
          if (cx1 <= cx0 || cy1 <= cy0) return;
          density = (((cx1 - cx0) * (cy1 - cy0)) / ((x1 - x0) * (y1 - y0))) * PIECE_DENSITY;
          [x0, y0, x1, y1] = [cx0, cy0, cx1, cy1];
        }
        const wanted = Math.max(density > 0.05 ? 1 : 0, Math.round(habitat.n * density));
        let placed = 0;
        const building = isBuilding(habitat.draw);
        for (let tries = 0; tries < wanted * (reachable ? 90 : 30) && placed < wanted; tries++) {
          const size = (habitat.size[0] + random() * (habitat.size[1] - habitat.size[0])) * k * (building ? BUILDING_SIZE : 1);
          const x = x0 + random() * (x1 - x0);
          const y = y0 + random() * (y1 - y0);
          const box = moveBox(scaleBox(art.box, size), x, y);
          const onLand = [[x, y], [box[0], y], [box[2], y], [x, box[1]]].every(([px, py]) => geo.land(px, py));
          if (!onLand || !inWorld(box) || !seen(box) || !planner.free(box, 4) || (building && !stoodClear(box))) continue;
          planner.add("decor", habitat.draw, box);
          out.decor.push({ name: habitat.draw, x, y, k: size, box });
          placed++;
        }
      });

      // the whole view leaves no bare patch of land: where a cell of the frame holds nothing, a plant of the region (of a habitat that
      // covers that spot, else the commonest one) stands there
      if (mode.name === "far") {
        const habitats = (scene.land || []).filter((habitat) => !isBuilding(habitat.draw));
        const areaOf = (habitat) => {
          const [ax0, ay0] = geo.toXY(habitat.area[0], habitat.area[3]);
          const [ax1, ay1] = geo.toXY(habitat.area[2], habitat.area[1]);
          return [ax0, ay0, ax1, ay1];
        };
        const commonest = [...habitats].sort((a, b) => b.n - a.n)[0];
        for (let cy = FILL_CELL / 2; cy < geo.world.h; cy += FILL_CELL) {
          for (let cx = FILL_CELL / 2; cx < geo.world.w; cx += FILL_CELL) {
            const x = cx + (random() - 0.5) * FILL_CELL * 0.4;
            const y = cy + (random() - 0.5) * FILL_CELL * 0.4;
            if (!geo.land(x, y)) continue;
            const covers = (habitat) => {
              const [ax0, ay0, ax1, ay1] = areaOf(habitat);
              return x >= ax0 && x <= ax1 && y >= ay0 && y <= ay1;
            };
            const here = habitats.filter(covers);
            const habitat = here.length ? here[Math.floor(random() * here.length)] : commonest;
            if (!habitat) continue;
            const art = artOf(scene, habitat.draw);
            const size = (habitat.size[0] + random() * (habitat.size[1] - habitat.size[0])) * k;
            const box = moveBox(scaleBox(art.box, size), x, y);
            const onLand = [[x, y], [box[0], y], [box[2], y], [x, box[1]]].every(([px, py]) => geo.land(px, py));
            if (!onLand || !inWorld(box) || !seen(box) || !planner.free(box, FILL_GAP)) continue;
            planner.add("decor", habitat.draw, box);
            out.decor.push({ name: habitat.draw, x, y, k: size, box });
          }
        }
      }

      // waves: patches of water that are not on anything, spread over the map in a grid (a trip may have its sea on any side, or none)
      const patch = scaleBox([-26, -8, 26, 6], k);
      const [columns, rows] = [3, 4];
      const ripples = reachable ? Math.round(RIPPLE_DENSITY * reachable.area)
        : Math.round(mode.ripples * (mode.pxPerDegree ? (geo.scale / mode.pxPerDegree) ** 2 : 1));
      for (let tries = 0; tries < ripples * 40 && out.ripples.length < ripples; tries++) {
        const cell = tries % (columns * rows);
        const x = ((cell % columns) + random()) * (geo.world.w / columns);
        const y = (Math.floor(cell / columns) + random()) * (geo.world.h / rows);
        const box = moveBox(patch, x, y);
        if (!inWorld(box) || !seen(box) || !isSea(growBox(box, 8, 6)) || !planner.free(box, 10)) continue;
        planner.add("ripple", "wave", box);
        out.ripples.push({ x, y, k, box, sweep: growBox(box, 8, 0) });
      }
      return out;
    };
    return out;
  }

  // ── painting ──
  const escape = (text) => String(text).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const at = (x, y, k, inner) => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${k.toFixed(3)})">${inner}</g>`;
  const dot = (list) => list.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join("L");
  // the road ahead: the first one goes with the ink (light dots on the dark land, dark dots on the light one: white was lost there)
  const TRAILS = ["color-mix(in srgb, var(--ink) 80%, var(--viaje-tierra))",
    "var(--viaje-g2)", "var(--viaje-g5)", "var(--viaje-rosa)"];

  /** The water of the lakes of a scene, over the land. */
  const lakeShores = (geo, k) => geo.lakes.map((lake) => `<path d="M${dot(lake)}Z" fill="var(--viaje-mar)" stroke="var(--viaje-orilla)"`
    + ` stroke-width="${3 * k}" stroke-linejoin="round"/>`).join("");

  const walkedOf = (e) => (e.estado === "hecha" ? e.km : e.estado === "cerrada" ? 0 : e.km_hechos);

  /** The path of the line of a stage between two of its km (empty when there is nothing between them). */
  function stretchPath(geo, e, from, to) {
    if (to <= from) return "";
    const curve = geo.curveOf(e);
    const points = [VIAJE_ORDEN.hastaKm(curve, from).slice(-1)[0], ...VIAJE_ORDEN.hastaKm(curve, to).filter((p) => p[2] > from)];
    return `M${dot(points.map((p) => geo.toXY(p[0], p[1])))}`;
  }

  /** The colours of the done trail: [{color, from, to}]. In a group, a stretch for what each person put in (`reparto`, Python's order,
   *  the same as the bar under the map); plain gray when that is not known. A person's own trail has one colour. */
  function sharesOf(e, walked, group) {
    const shares = e.reparto || [];
    const total = shares.reduce((sum, x) => sum + x.km, 0);
    if (!total) return [{ color: group && e.estado === "hecha" ? "var(--muted)" : "var(--accent)", from: 0, to: walked }];
    let from = 0;
    return shares.map((x, i) => {
      const to = i === shares.length - 1 ? walked : from + (x.km * walked) / total;
      const share = { color: DIBUJOS.col(`g${x.color}`), from, to };
      from = to;
      return share;
    });
  }

  /** The fixed layer: one svg. `ops` = what the stage buttons call. */
  function fixedLayer(trip, scene, built, ops) {
    const { geo, k } = built;
    const svg = sv("svg", { class: "mg-fijo", width: geo.world.w, height: geo.world.h, viewBox: `0 0 ${geo.world.w} ${geo.world.h}`,
      focusable: "false" });
    const coast = `M${dot(geo.coast)}Z${geo.islands.map((island) => `M${dot(island)}Z`).join("")}`;
    const shore = `<path d="${coast}" fill="var(--viaje-tierra)"`;
    const body = sv("g", {});
    const drawing = (name) => (artOf(scene, name) ? artOf(scene, name).art : DIBUJOS.dib(name));
    const places = built.stagePlaces.map((s) => at(s.x, s.y, s.k, DIBUJOS.dib(s.name))).join("");
    const towns = built.towns.map((t) => at(t.x, t.y, t.k, DIBUJOS.dib(t.name))).join("");
    const plants = built.decor.map((d) => at(d.x, d.y, d.k, drawing(d.name))).join("");
    const roads = sv("g", {});
    trip.etapas.forEach((e, i) => {
      const walked = walkedOf(e);
      if (built.shown(e)) {
        roads.append(sv("path", { d: `M${dot(built.lines[i])}`, fill: "none", stroke: TRAILS[e.pieza % TRAILS.length],
          "stroke-width": 3 * k, "stroke-linecap": "round", "stroke-dasharray": `0.1 ${7 * k}`, opacity: 0.9 }));
      }
      if (walked <= 0) return;
      const stretch = (from, to, tint, width, cap) => sv("path", { "data-hecho": e.id, "data-from": from, "data-to": to,
        d: stretchPath(geo, e, from, to), fill: "none", stroke: tint, "stroke-width": width * k, "stroke-linecap": cap,
        "stroke-linejoin": "round" });
      roads.append(sv("g", e.estado === "hecha" ? { class: "mg-hecho" } : {}, stretch(0, walked, "var(--viaje-camino)", 8.5, "round"),
        ...sharesOf(e, walked, ops.grupo).map((x) => stretch(x.from, x.to, x.color, 5, "butt"))));
    });
    trip.etapas.filter((e) => built.shown(e) || e.estado === "hecha").forEach((e) => e.pueblos.slice(0, -1).forEach((town) => {
      const [x, y] = geo.toXY(town.lon, town.lat);
      roads.append(sv("circle", { "data-de": e.id, "data-km": town.km, cx: x.toFixed(1), cy: y.toFixed(1), r: 4 * k,
        fill: town.pasado ? "var(--accent)" : "var(--surface)", stroke: "var(--ink)", "stroke-width": 1.5 }));
    }));
    const [sx, sy] = geo.toXY(trip.etapas[0].salida.lon, trip.etapas[0].salida.lat);
    roads.append(sv("circle", { cx: sx.toFixed(1), cy: sy.toFixed(1), r: 5, fill: "var(--surface)", stroke: "var(--ink)",
      "stroke-width": 2 }));
    body.innerHTML = `<rect width="${geo.world.w}" height="${geo.world.h}" fill="var(--viaje-mar)"/>`
      + `${shore} stroke="var(--viaje-mar2)" stroke-opacity=".45" stroke-width="${22 * k}" stroke-linejoin="round"/>`
      + `${shore} stroke="var(--viaje-orilla)" stroke-width="${3 * k}" stroke-linejoin="round"/>`
      + lakeShores(geo, k) + plants + towns + places;
    svg.append(body, roads);
    svg.append(...[...built.scratch.children]);   // leaders and names
    const buttons = built.nodes.map((n) => {
      const button = VIAJE_ORDEN.botonEtapa(n.stage, n.x, n.y, ops);
      button.dataset.x = String(Math.round(n.x));
      button.dataset.y = String(Math.round(n.y));
      const label = button.getAttribute("aria-label");
      if (built.mode === "far") button.setAttribute("aria-label", `${label}. ${T("sitio.viaje.cerca_acercar")}`);
      return button;
    });
    svg.append(...buttons);
    return svg;
  }

  const MOTION = {   // the CSS class of the inner element of a living thing
    bob: "mg-bob", drift: "mg-drift", fly: "mg-fly", run: "mg-run", drive: "mg-drive", leap: "mg-leap", still: "",
  };

  /** The runners on the living layer: a box at their exact km with the dot, the tail that joins them with it and the squad.
   *  `paint({ point, side, ms, running, party, slide })` moves the box (only a transform) and, with `slide` 0..1, the squad from above
   *  the route to where they stand. `dance` = the frame of the dance of the viewer's monito (0 = still). */
  function createRunners({ lista, resto }, built) {
    const { stand, runner: home } = built;
    const svgOf = (cls) => sv("svg", { class: cls, width: 1, height: 1, viewBox: "0 0 1 1", overflow: "visible", "aria-hidden": "true",
      focusable: "false" });
    const u = stand.size / (RUNNER_SIZE * NEAR.runnerScale);   // the whole view draws all of it smaller
    const ground = svgOf("mg-pie");
    const tail = sv("path", { class: "mg-piquito", fill: "var(--ink)", opacity: 0.85 });
    const mark = sv("circle", { class: "mg-marca", r: 6 * u, fill: "var(--accent)", stroke: "var(--surface)" });
    mark.setAttribute("stroke-width", 2.5 * u);
    ground.append(tail, mark);
    const figure = svgOf("mg-mono");
    const squad = CORREDOR.peloton(figure, lista, resto);
    const node = h("div", { class: "mg-c mg-mono-box", style: `left:${home[0].toFixed(1)}px;top:${home[1].toFixed(1)}px;` }, ground,
      h("div", { class: "mg-m mg-bob", style: "--mg-dur:1.6s" }, figure));
    const paintTail = (x, y, aside) => {
      if (!aside) {   // a beak under their feet
        const feet = y + 2 * u;
        tail.setAttribute("d", `M${-5 * u} ${feet}L${5 * u} ${feet}L0 ${-5 * u}Z`);
        tail.setAttribute("stroke", "none");
        return;
      }
      const [toX, toY] = tailEnd(stand, x, y);
      tail.setAttribute("d", `M0 0L${toX} ${toY}`);
      tail.setAttribute("stroke", "var(--ink)");
      tail.setAttribute("stroke-width", 2 * u);
      tail.setAttribute("stroke-linecap", "round");
    };
    const paint = ({ point = home, side = 1, ms = 0, running = false, party = false, slide = 1 } = {}) => {
      node.style.transform = running || party || point !== home
        ? `translate(${(point[0] - home[0]).toFixed(1)}px, ${(point[1] - home[1]).toFixed(1)}px)` : "";
      const x = stand.dx * slide;
      const y = -stand.raise + (stand.dy + stand.raise) * slide;
      const moved = Math.abs(x) > 0.5 || Math.abs(y + stand.raise) > 0.5;
      paintTail(x, y, moved);
      // celebrating: open arms («festeja» hides them behind the head) and small jumps
      const hop = party ? Math.abs(Math.sin(ms / 130)) * PARTY_HOP * u : 0;
      squad.coloca(x, y - hop, stand.size, side);
      squad.pose(running ? "corre" : party ? "gana" : "quieto", running ? ms / 95 : 0);
    };
    const rest = () => paint({ side: built.facing });
    rest();
    return { node, figure, squad, paint, rest, mine: lista.findIndex((q) => q && q.yo), dance: 0 };
  }

  /** The living layer: one element per thing, positioned by left/top; the animation runs on the inner element. */
  function livingLayer(trip, scene, built, ops) {
    const layer = h("div", { class: "mg-vivo" });
    const items = [];
    const random = seeded(seedOf("life"));
    const add = (element, entry) => {
      layer.append(element);
      items.push({ element, sweep: entry.sweep });
    };
    built.ripples.forEach((r) => {
      const wave = h("div", { class: "mg-c mg-ola mg-rest", style: `left:${r.x.toFixed(0)}px;top:${r.y.toFixed(0)}px;` });
      const timing = `--mg-dur:${(5 + random() * 3).toFixed(1)}s;--mg-delay:-${(random() * 6).toFixed(1)}s`;
      wave.innerHTML = `<div class="mg-m mg-sway" style="${timing}">`
        + `<svg width="1" height="1" viewBox="0 0 1 1" overflow="visible" focusable="false" aria-hidden="true">`
        + `<path transform="scale(${r.k})" d="M-26 0q6.5 -7 13 0t13 0t13 0t13 0M-14 7q5 -5 10 0t10 0" fill="none"`
        + ` stroke="var(--viaje-mar2)"`
        + ` stroke-width="2.5" stroke-linecap="round"/></svg></div>`;
      add(wave, r);
    });
    built.living.forEach((entry, index) => {
      const { thing } = entry;
      const art = artOf(scene, thing.draw);
      const tappable = !!thing.react;
      const [x0, y0, x1, y1] = scaleBox(art.box, entry.k);
      const side = 44;
      const hit = [Math.min(x0, (x0 + x1) / 2 - side / 2), Math.min(y0, (y0 + y1) / 2 - side / 2),
        Math.max(x1, (x0 + x1) / 2 + side / 2), Math.max(y1, (y0 + y1) / 2 + side / 2)];
      const rectOf = (cls, box) => `<rect class="${cls}" x="${box[0].toFixed(1)}" y="${box[1].toFixed(1)}"`
        + ` width="${(box[2] - box[0]).toFixed(1)}"`
        + ` height="${(box[3] - box[1]).toFixed(1)}" fill="transparent"/>`;
      const name = tappable ? T(`sitio.viaje.${scene.texts}.${thing.id}`) : "";
      const attrs = tappable
        ? { class: `mg-c mv-thing mv-react r-${thing.react} mg-rest`, tabindex: "0", role: "button", "data-nombre": name,
          "aria-label": T("sitio.viaje.cosa_ver", { cosa: name }), "data-i": String(index) }
        : { class: "mg-c mg-ambient mg-rest", "aria-hidden": "true" };
      const node = h("div", { ...attrs, style: `left:${entry.x.toFixed(0)}px;top:${entry.y.toFixed(0)}px;` });
      const mover = thing.reach ? `--mg-dx:${(thing.reach[0] * entry.reachK).toFixed(0)}px;` : "";
      const timing = `--mg-dur:${thing.duration || 6}s;--mg-delay:-${(random() * 5).toFixed(1)}s;`;
      node.innerHTML = `<div class="mg-m ${MOTION[thing.move || "bob"]}" style="${mover}${timing}">`
        + `<svg width="1" height="1" viewBox="0 0 1 1" overflow="visible" focusable="false" aria-hidden="true">`
        + (tappable ? rectOf("mv-ring", hit) + rectOf("mv-stage", scaleBox(art.box, entry.k)) : "")
        + `<g transform="scale(${entry.k.toFixed(3)})"><g class="mv-art">${art.art}</g></g></svg></div>`;
      if (tappable) node.mgFact = T(`sitio.viaje.${scene.texts}.${thing.id}_x`);
      add(node, entry);
    });
    let runner = null;
    if (built.runner && typeof CORREDOR !== "undefined") {
      runner = createRunners(squadOf(trip, ops), built);
      layer.append(runner.node);
    }
    const mark = h("div", { class: "mg-sel", hidden: "hidden", "aria-hidden": "true" });
    layer.append(mark);
    return { layer, items, runner, mark };
  }

  /** The ring and the pressed state of the stage `id` in a built map (`current`), none when `id` is not one of its stages. */
  function markSelected(current, id) {
    if (!current) return;
    const node = current.built.nodes.find((n) => n.id === id);
    current.mark.hidden = !node;
    if (node) {
      const r = (node.stage.meta ? 9 : 7) + 8;
      const [left, top] = [(node.x - r).toFixed(0), (node.y - r).toFixed(0)];
      current.mark.style.cssText = `left:${left}px;top:${top}px;width:${2 * r}px;height:${2 * r}px;`;
    }
    current.fixed.querySelectorAll(".vo-nodo").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-etapa") === id));
    });
  }

  /** The two layers of a mode, built once. */
  /** The steps that build a mode (the plan, the fixed layer, the living layer); the last returns the result. A page that scrolls runs one
   *  step per frame (`buildSpread`) so no frame carries all the work; `buildMode` runs them at once. */
  function buildSteps(trip, scene, mode, frame, ops) {
    const state = {};
    return [
      () => { state.built = plan(trip, scene, mode, frame); },
      () => { state.fixed = fixedLayer(trip, scene, state.built, ops); },
      () => { state.living = livingLayer(trip, scene, state.built, ops); },
      () => ({ mode, built: state.built, fixed: state.fixed, ...state.living }),
    ];
  }
  function buildMode(trip, scene, mode, frame, ops) {
    return buildSteps(trip, scene, mode, frame, ops).map((step) => step()).pop();
  }
  /** Runs the steps one per animation frame, then calls `done(result)`; with no animation frames, all at once. */
  function buildSpread(steps, done) {
    let index = 0;
    const next = () => {
      const value = steps[index]();
      index += 1;
      if (index < steps.length) later();
      else done(value);
    };
    // a frame that never comes (no animation frames) runs the step now
    const later = () => {
      if (typeof requestAnimationFrame !== "function" || !requestAnimationFrame(next)) next();
    };
    later();
  }


  // ── the advance: with new km since what this account last saw, the runners run to where they are now ──
  /** What this account last saw of the trip ({e: stage, km}), stored as «stage:km»; null = nothing (or broken), undefined = nowhere to
   *  remember it. */
  function readSeen(key) {
    if (!key || typeof VISTOS === "undefined") return undefined;
    const mark = VISTOS.leer(key);
    if (mark === undefined) return undefined;
    const text = (mark && mark.valor) || "";
    const cut = text.lastIndexOf(":");
    const km = Number(text.slice(cut + 1) || NaN);
    return cut > 0 && Number.isFinite(km) ? { e: text.slice(0, cut), km } : null;
  }
  /** Only an old copy of the data is on screen: what it says is neither run nor noted. */
  const oldCopy = (ops) => !!(ops.copia && ops.copia()) || (typeof VISTOS !== "undefined" && VISTOS.esCopia());
  const seenKey = (trip, ops) => (ops.quien ? VIAJE_MAPA.llaveKm(ops.quien, trip.pais) : null);
  const stageUnderWay = (trip) => trip.etapas.find((e) => e.id === trip.ruta_actual) || null;

  /** The stretches to run from `seen` to today: [{e: stage, from, to}] or null (first time, nothing new, or the stage was changed by
   *  hand). Finishing a stage and going on in the next one of the trip are two stretches in a row; after a jump to another stage only
   *  the new one is run, from its start. */
  function newStretches(trip, seen) {
    const here = stageUnderWay(trip);
    if (!seen || !here) return null;
    const to = Math.min(here.km_hechos, here.km);
    if (seen.e === here.id) return to - seen.km >= RUN_LEAST_KM ? [{ e: here, from: seen.km, to }] : null;
    const before = trip.etapas.findIndex((e) => e.id === seen.e);
    const old = trip.etapas[before];
    if (!old || old.estado !== "hecha") return null;
    const joined = trip.etapas[before + 1] === here && old.km - seen.km >= RUN_LEAST_KM;
    const stretches = [...(joined ? [{ e: old, from: Math.max(0, seen.km), to: old.km }] : []),
      ...(to >= RUN_LEAST_KM ? [{ e: here, from: 0, to }] : [])];
    return stretches.length ? stretches : null;
  }

  /** The clock of a run of `stretches`: `at(ms)` -> {share: 0..1 of the way, party: celebrating at the end of a stage}, `end` = when
   *  the runners have stopped. The way takes RUN_MS however long it is, plus the party of each stage finished in it. */
  function runClock(stretches) {
    const whole = stretches.reduce((sum, x) => sum + x.to - x.from, 0);
    const unease = (share) => (share < 0.5 ? Math.cbrt(share / 4) : 1 - Math.cbrt(2 * (1 - share)) / 2);   // the inverse of `suave`
    let walked = 0;
    const goals = stretches.map(({ e, from, to }) => {
      walked += to - from;
      return to >= e.km - 1e-6 ? { share: walked / whole, ms: unease(walked / whole) * RUN_MS } : null;
    }).filter(Boolean);
    const at = (ms) => {
      let time = ms - RUN_WAIT_MS;
      for (const goal of goals) {
        if (time < goal.ms) break;
        if (time < goal.ms + PARTY_MS) return { share: goal.share, party: true };
        time -= PARTY_MS;
      }
      return { share: VIAJE_MAPA.suave(Math.max(0, Math.min(time / RUN_MS, 1))), party: false };
    };
    return { at, end: RUN_WAIT_MS + RUN_MS + PARTY_MS * goals.length };
  }

  /** The last town passed at `share` of the run, or null: {name, index} (its place among all the ones of the run). */
  function townPassed(stretches, now) {
    const passed = stretches.flatMap(({ e, from }, index) => {
      const km = index < now.index ? stretches[index].to : index === now.index ? now.km : from;
      return e.pueblos.filter((town) => town.km > from + 1e-6 && town.km <= km + 1e-6);
    });
    return passed.length ? { name: passed[passed.length - 1].nombre, index: passed.length } : null;
  }

  /** The stretch and km at `share` (0..1) of all the stretches. */
  function alongStretches(stretches, share) {
    let left = share * stretches.reduce((sum, x) => sum + x.to - x.from, 0);
    for (let index = 0; index < stretches.length; index++) {
      const { from, to } = stretches[index];
      if (left <= to - from || index === stretches.length - 1) return { index, km: Math.min(from + left, to) };
      left -= to - from;
    }
    return { index: 0, km: stretches[0].from };
  }

  /** The advance of one map: `ctl.run` is what is left to run (null = nothing). Only the close map runs, only in sight. */
  function wireRun(ctl, flush) {
    const { box, camera } = ctl;
    let frame = 0;
    let retry = 0;
    let inSight = false;
    const sign = VIAJE_MAPA.newSign();
    sign.classList.add("mg-paso");
    box.append(sign);
    const say = (name) => {
      if (name) sign.firstChild.textContent = T(ctl.ops.grupo ? "sitio.viaje.g_paso" : "sitio.viaje.paso", { lugar: name });
      sign.firstChild.hidden = !name;
    };
    const still = () => reduced() || typeof IntersectionObserver === "undefined" || typeof requestAnimationFrame !== "function";
    const note = () => {
      const [key, here] = [seenKey(ctl.trip, ctl.ops), stageUnderWay(ctl.trip)];
      if (!key || !here || typeof VISTOS === "undefined" || oldCopy(ctl.ops)) return;
      VISTOS.marcar(key, { valor: `${here.id}:${here.km_hechos}` });
    };
    const halt = () => {
      cancelAnimationFrame(frame);
      clearTimeout(retry);
      frame = 0;
    };
    /** One picture of the run, at `run.ms`. The rest of the map is not touched. */
    const picture = () => {
      const { run } = ctl;
      const { built, fixed, runner } = ctl.built.near;
      const { geo } = built;
      const { share: eased, party } = run.clock.at(run.ms);
      const share = run.ms >= run.clock.end ? 1 : Math.min(eased, 1 - 1e-9);   // celebrating at the very end, they are not there yet
      const now = alongStretches(run.stretches, eased);
      let point = built.runner;
      run.stretches.forEach(({ e, from, to }, index) => {
        const km = index < now.index ? to : index > now.index ? from : now.km;
        fixed.querySelectorAll(`[data-hecho="${e.id}"]`).forEach((trail) => {
          const [start, end] = [Number(trail.getAttribute("data-from")), Number(trail.getAttribute("data-to"))];
          trail.setAttribute("d", stretchPath(geo, e, start, Math.min(end, km)));
        });
        fixed.querySelectorAll(`circle[data-de="${e.id}"]`).forEach((town) => {
          town.setAttribute("fill", Number(town.getAttribute("data-km")) <= km + 1e-6 ? "var(--accent)" : "var(--surface)");
        });
        if (index === now.index) {
          const [lon, lat] = VIAJE_ORDEN.hastaKm(geo.curveOf(e), km).slice(-1)[0];
          point = geo.toXY(lon, lat);
        }
      });
      const slide = share < 1 ? 0 : VIAJE_MAPA.suave(Math.min((run.ms - run.clock.end) / RUN_SLIDE_MS, 1));
      const side = share < 1 ? facingAt(geo, run.stretches[now.index].e, now.km) : built.facing;
      runner.paint({ point: share < 1 ? point : built.runner, side, ms: run.ms, running: share > 0 && share < 1 && !party, party, slide });
      const town = townPassed(run.stretches, now);
      if (town && town.index !== run.told) {
        run.told = town.index;
        run.toldAt = run.ms;
        say(town.name);
      } else if (run.toldAt !== null && run.ms - run.toldAt >= VIAJE_MAPA.LETRERO) {
        run.toldAt = null;
        say(null);
      }
      return { point, eased };
    };
    /** How far down the middle of the window may be with the runners at the height `y`, so their heads stay under the sign. */
    const lowest = (y) => {
      const { stand } = ctl.built.near.built;
      return y - stand.raise + stand.box[1] - SIGN_ROOM + ctl.frameSize()[1] / 2;
    };
    /** Where the window looks before the run starts: at where the runners start. */
    ctl.runHome = () => {
      const { built } = ctl.built.near;
      const { e, from } = ctl.run.stretches[0];
      const [lon, lat] = VIAJE_ORDEN.hastaKm(built.geo.curveOf(e), from).slice(-1)[0];
      const start = built.geo.toXY(lon, lat);
      const [x, y] = homeView({ ...built, runner: start }, ctl.frameSize());
      return [x, Math.min(y, lowest(start[1]))];
    };
    ctl.paintRun = () => { if (ctl.run && ctl.built.near) picture(); };
    const tick = (time) => {
      frame = 0;
      const { run } = ctl;
      if (!run || !box.isConnected || ctl.mode !== "near") return;
      run.ms += run.previous === null ? 0 : Math.min(time - run.previous, 64);   // after a pause it goes on where it was
      run.previous = time;
      const { point, eased } = picture();
      if (run.follow) {
        const { x, y } = { x: camera.state.cx, y: camera.state.cy };
        run.offset = run.offset || [x - point[0], y - point[1]];
        const goal = ctl.home();
        const last = ctl.built.near.built.runner;
        const lean = [0, 1].map((axis) => run.offset[axis] + (goal[axis] - last[axis] - run.offset[axis]) * eased);
        const y1 = point[1] + lean[1];
        const over = Math.max(0, y1 - lowest(point[1])) * (1 - eased ** 6);   // (at the end the window is where it opens)
        camera.centerOn({ x: point[0] + lean[0], y: y1 - over });
        flush();
      }
      if (run.ms >= run.clock.end && !run.noted) {
        run.noted = true;
        note();
      }
      if (run.ms < run.clock.end + RUN_SLIDE_MS || run.toldAt !== null) frame = requestAnimationFrame(tick);
      else ctl.run = null;
    };
    /** Starts (or goes on with) what is left to run, if it can be seen; with nothing to run, what is on screen is noted as seen. */
    ctl.kick = () => {
      if (!inSight || !box.isConnected || frame) return;
      clearTimeout(retry);
      if (oldCopy(ctl.ops)) {   // an old copy is on screen: neither run nor noted until the fresh answer
        retry = setTimeout(ctl.kick, COPY_RETRY_MS);
        return;
      }
      if (!ctl.run) {
        note();
        return;
      }
      if (ctl.mode !== "near") return;
      ctl.stopDance();
      ctl.run.previous = null;
      frame = requestAnimationFrame(tick);
    };
    /** What there is to run with the trip as it is now (when the map is built and when a new answer comes). */
    const runOf = (stretches) => (stretches && !still() ? { stretches, clock: runClock(stretches), ms: 0, previous: null,
      follow: true, offset: null, noted: false, told: 0, toldAt: null } : null);
    ctl.setRun = () => {
      halt();
      say(null);
      const seen = readSeen(seenKey(ctl.trip, ctl.ops));
      ctl.run = runOf(newStretches(ctl.trip, seen));
    };
    /** The dance of the viewer's monito stops where it is (a run starts, or the map goes away). */
    ctl.stopDance = () => {
      const { near } = ctl.built;
      if (!near || !near.runner || !near.runner.dance) return;
      cancelAnimationFrame(near.runner.dance);
      near.runner.dance = 0;
    };
    /** The person looked at the whole trip in the middle of the run: it ends there. */
    ctl.endRun = () => {
      halt();
      if (!ctl.run || ctl.run.ms <= RUN_WAIT_MS) return;
      if (!ctl.run.noted) note();
      ctl.run.ms = ctl.run.clock.end + RUN_SLIDE_MS;
      ctl.paintRun();
      say(null);
      ctl.run = null;
    };
    ctl.haltRun = halt;
    if (typeof IntersectionObserver !== "function") {
      note();
      return;
    }
    const watcher = new IntersectionObserver((entries) => {
      const entry = entries[entries.length - 1];
      const height = entry.intersectionRect ? entry.intersectionRect.height : 0;   // half the map or half the screen, whichever is less
      inSight = height > 0 && height >= Math.min(entry.boundingClientRect.height, innerHeight) * 0.49;
      if (inSight) ctl.kick();
      else halt();
    }, { threshold: [0, 0.25, 0.5] });
    watcher.observe(box);
    ctl.runWatcher = watcher;
  }

  /** What the map on the page shows of the road ahead: the stage under way and the next one of the trip that is not done. */
  function nearStages(trip) {
    const now = trip.etapas.findIndex((e) => e.id === trip.ruta_actual);
    const next = trip.etapas.find((e, i) => i > now && e.estado !== "hecha");
    return [trip.ruta_actual, ...(now >= 0 && next ? [next.id] : [])];
  }

  // ── the controller of one map ──
  /** What the fixed layer shows: the walked line of every stage, where the runner is and what the runner wears. */
  const signatureOf = (trip, ops) => [trip.pais, trip.ruta_actual, JSON.stringify([ops.corredor || {}, trip.peloton || null]),
    !!trip.resumen,
    ...trip.etapas.map((e) => `${e.id}:${e.estado}:${e.km_hechos}:${JSON.stringify(e.reparto || 0)}`)].join("|");
  const shapeOf = (trip) => [trip.pais, trip.ruta_actual, ...trip.etapas.map((e) => `${e.id}/${e.pieza}`)].join("|");
  const pieceSignatureOf = (trip, ops, piece) => `${signatureOf(trip, ops)}|piece${piece}`;
  const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const nowMs = () => (typeof performance !== "undefined" ? performance.now() : 0);

  /** Where the window looks when it opens: the runner in the middle, moved just enough to have one place with its name in it (never the
   *  runner alone on a bare trail). `built` = the close map, `frame` = [width, height] of the window. */
  function homeView(built, frame) {
    const { runner, rooms = HOME_ROOMS } = built;
    const reachOf = (room) => [Math.max(frame[0] / 2 - room[0], 0), Math.max(frame[1] / 2 - room[1], 0)];
    const size = ([dx, dy]) => Math.hypot(dx, dy);
    for (const [placeReach, runnerReach] of rooms.map((pair) => pair.map(reachOf))) {
      // how far the window has to go, on one axis, for a place at `gap` px from the runner
      const shiftOf = (gap, axis) => Math.sign(gap) * Math.max(Math.abs(gap) - placeReach[axis], 0);
      const options = built.places.map(([x, y]) => [shiftOf(x - runner[0], 0), shiftOf(y - runner[1], 1)]);
      const fits = ([dx, dy]) => Math.abs(dx) <= runnerReach[0] && Math.abs(dy) <= runnerReach[1];
      const best = options.filter(fits).sort((a, b) => size(a) - size(b))[0];
      if (best) return [runner[0] + best[0], runner[1] + best[1]];
    }
    return runner;
  }

  /** Where «Ver resumen» goes: the first of its places that covers, in the window as it opens (its middle at `middle`), no name, city,
   *  drawing of a city nor the runners; else the one that covers least. `size` = one of SUMMARY_SIZES. */
  function summarySpot({ planner }, middle, [w, h2], size = SUMMARY_SIZES.redondo) {
    const kinds = ["label", "node", "place", "town", "dot", "runner"];
    const heavy = ["label", "runner"];
    const things = planner.taken.filter((thing) => kinds.includes(thing.kind)).map(({ kind, box }) => ({
      weight: heavy.includes(kind) ? 3 : 1, box: moveBox(box, w / 2 - middle[0], h2 / 2 - middle[1]) }));
    const covered = REPEAT_SPOTS.map(([name, boxIn]) => ({ name,
      cost: things.filter((thing) => overlaps(boxIn(w, h2, size), thing.box)).reduce((sum, thing) => sum + thing.weight, 0) }));
    return covered.reduce((best, x) => (x.cost < best.cost ? x : best)).name;
  }

  /** The viewer's monito of the close map opens its small menu (the one of the classic map); a city under it keeps its own tap. */
  function wireMine(ctl) {
    const { runner } = ctl.built.near;
    if (!runner || runner.mine < 0 || !ctl.trip.activo || (typeof deCoach === "function" && deCoach())) return;
    runner.figure.removeAttribute("aria-hidden");
    VIAJE_MAPA.monitoMio(runner.figure, runner.squad, runner.mine, ctl.trip.pais, {
      bailando: () => !!ctl.run || !!runner.dance,
      pinta: () => { if (!ctl.run) runner.rest(); },
      marca: (id) => { runner.dance = id; },
      under: (ev) => {
        const below = document.elementsFromPoint ? document.elementsFromPoint(ev.clientX, ev.clientY) : [];
        const city = below.map((node) => (node.closest ? node.closest(".vo-nodo") : null)).find(Boolean);
        if (city) ctl.ops.tocar(city.getAttribute("data-etapa"));
        return !!city;
      },
    });
  }

  function create(trip, ops) {
    const scene = scenes[trip.pais];
    const ctl = { trip, scene, ops, mode: "near", built: {}, dragged: false, signature: signatureOf(trip, ops), frame: 0, glide: 0 };
    const label = T("sitio.viaje.orden.mapa_todo", { viaje: ctl.trip.nombre });
    const world = h("div", { class: "mg-mundo" });
    const box = h("div", { class: "mg-caja v-pan", role: "group", "aria-label": label }, world);
    ctl.box = box;
    ctl.world = world;
    // on the whole view a tap on a city brings the map close to it; close up it opens its sheet
    const tocar = (...args) => (ctl.mode === "far" ? goTo(args[0]) : ctl.ops.tocar(...args));
    const proxy = { estado: { sel: null }, tocar,
      get corredor() { return ctl.ops.corredor; }, get grupo() { return ctl.ops.grupo; } };
    // `ops.frame` = [width, height] of the place it has to fill (the full screen); without it, the usual frame at the width of the box
    const frameSize = () => {
      const { frame } = ctl.ops;
      if (frame) return [box.clientWidth || frame[0], box.clientHeight || frame[1]];
      const width = (box.clientWidth || BOX_SIZE[0]);
      return [width, Math.round((width * BOX_SIZE[1]) / BOX_SIZE[0])];
    };
    ctl.frameSize = frameSize;
    const camera = MAPA_CAMARA.create({ width: BOX_SIZE[0], height: BOX_SIZE[1] });
    ctl.camera = camera;
    const modeOf = (name) => {
      if (!ctl.built[name]) {
        const mode = { ...(name === "near" ? NEAR : FAR), only: ctl.ops.onlyCurrent ? nearStages(ctl.trip) : null };
        ctl.built[name] = buildMode(ctl.trip, scene, mode, frameSize(), proxy);
        if (name === "near") wireMine(ctl);
      }
      return ctl.built[name];
    };

    // what is on screen, and the one write per frame
    let awake = new Set();
    let lastWake = null;
    const wake = (view, force) => {
      const current = ctl.built[ctl.mode];
      if (!force && lastWake && Math.abs(view.x - lastWake.x) + Math.abs(view.y - lastWake.y) < WAKE_STEP) return;
      lastWake = view;
      const next = new Set(awakeIndexes(current.items, view, WAKE_MARGIN));
      current.items.forEach((item, index) => {
        const on = next.has(index);
        if (on !== awake.has(index)) item.element.classList.toggle("mg-rest", !on);
      });
      awake = next;
    };
    const flush = () => {
      ctl.frame = 0;
      const view = camera.viewBox();
      world.style.transform = `translate3d(${(-view.x).toFixed(1)}px, ${(-view.y).toFixed(1)}px, 0)`;
      wake(view, false);
    };
    const schedule = () => {
      if (ctl.frame) return;
      ctl.frame = typeof requestAnimationFrame === "function" ? requestAnimationFrame(flush) : 0;
      if (!ctl.frame) flush();
    };
    ctl.schedule = schedule;

    wireRun(ctl, () => flush());
    const home = () => {
      const current = ctl.built.near.built;
      if (current.runner) return homeView(current, frameSize());
      return current.geo.toXY(ctl.trip.etapas[0].salida.lon, ctl.trip.etapas[0].salida.lat);
    };
    ctl.home = home;
    function show(name) {
      if (name === "far") ctl.endRun();
      const current = modeOf(name);
      // coming back finds it where it was
      if (ctl.mode === "near" && ctl.opened) ctl.nearView = { x: camera.state.cx, y: camera.state.cy };
      ctl.mode = name;
      box.classList.toggle("v-pan", name === "near");
      box.classList.toggle("mg-todo", name === "far");
      world.replaceChildren(current.fixed, current.layer);
      world.style.width = `${current.built.geo.world.w}px`;
      world.style.height = `${current.built.geo.world.h}px`;
      const [width, height] = frameSize();
      camera.resize(width, height);
      const size = current.built.geo.world;
      const keep = current.built.geo.reach ? (x, y) => current.built.geo.reach.project(x, y) : null;
      camera.state.limits = { box: { x: 0, y: 0, w: size.w, h: size.h }, minZoom: 1, maxZoom: 1, keep };
      if (name === "far") camera.centerOn({ x: size.w / 2, y: size.h / 2 });
      else if (ctl.nearView) camera.centerOn(ctl.nearView);
      else {
        const [x, y] = ctl.run ? ctl.runHome() : home();
        camera.centerOn({ x, y });
      }
      ctl.opened = ctl.opened || name === "near";
      awake = new Set();
      lastWake = null;
      current.items.forEach((item) => item.element.classList.add("mg-rest"));
      flush();
      wake(camera.viewBox(), true);
      ctl.setSel(ctl.ops.estado.sel);
      if (name === "near") {
        ctl.paintRun();
        ctl.kick();
      }
    }
    ctl.show = show;

    /** From the whole view to the close map, with the stage `id` in the middle of the window. */
    function goTo(id) {
      const node = modeOf("near").built.nodes.find((n) => n.id === id);
      if (!node) return;
      if (ctl.run) ctl.run.follow = false;
      ctl.nearView = { x: node.x, y: node.y };
      show("near");
      refreshButtons();
      const button = world.querySelector(`.vo-nodo[data-etapa="${id}"]`);
      if (button) button.focus({ preventScroll: true });
    }

    ctl.setSel = (id) => markSelected(ctl.built[ctl.mode], id);

    // the buttons: «Ver todo» / «Acercar» and back to the runner
    const toggle = h("button", { type: "button", id: "mg-cerca", class: "v-cerca", onclick: () => {
      show(ctl.mode === "near" ? "far" : "near");
      refreshButtons();
      toggle.focus({ preventScroll: true });
    } });
    const center = h("button", { type: "button", id: "mg-center", class: "v-center", onclick: () => {
      if (typeof MAPA_VIDA !== "undefined") MAPA_VIDA.close();
      glideTo(home());
    } });
    center.innerHTML = '<svg viewBox="0 0 24 24" focusable="false" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75"'
      + ' stroke-linecap="round"><circle cx="12" cy="12" r="6.5"/><path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4"/>'
      + '<circle cx="12" cy="12" r="1.6" fill="currentColor" stroke="none"/></svg>';
    const summary = h("button", { type: "button", class: "v-center mg-resumen", hidden: "hidden", onclick: () => {
      const url = urlResumen(ctl.ops.quien, ctl.trip.pais);
      abrirResumen(url, { volver: summary, vigente: () => box.isConnected !== false });
    } });
    /** Shape, words and place of «Ver resumen», on the close map of a trip with something to tell. */
    function placeSummary() {
      const shape = SUMMARY_SIZES[ctl.ops.resumen] ? ctl.ops.resumen : null;
      const coach = typeof deCoach === "function" && deCoach();
      summary.hidden = ctl.mode !== "near" || !shape || !ctl.trip.resumen || !!coach;
      if (summary.hidden) return;
      const round = shape === "redondo";
      const label = T("sitio.resumen.boton");
      summary.classList.toggle("mg-pastilla", !round);
      summary.setAttribute("aria-label", label);
      summary.replaceChildren(...[icono("play", round ? 22 : 16), round ? null : h("span", {}, label)].filter(Boolean));
      REPEAT_SPOTS.forEach(([name]) => summary.classList.remove(name));
      const { built } = ctl.built.near;
      const middle = built.geo.reach ? built.geo.reach.project(...home()) : home();   // the window stays inside what can be reached
      summary.classList.add(summarySpot(built, middle, frameSize(), SUMMARY_SIZES[shape]));
    }
    ctl.placeSummary = placeSummary;
    function refreshButtons() {
      const near = ctl.mode === "near";
      toggle.textContent = T(near ? "sitio.viaje.cerca_todo" : "sitio.viaje.cerca_acercar");
      const mine = ctl.trip.activo && ctl.trip.ruta_actual;
      const key = !mine ? "sitio.viaje.center_start" : ctl.ops.grupo ? "sitio.viaje.center_group" : "sitio.viaje.center_me";
      center.setAttribute("aria-label", T(key));
      center.setAttribute("title", T(key));
      center.hidden = !near;
      placeSummary();
    }
    box.append(summary, center, toggle);

    function glideTo(point) {
      cancelAnimationFrame(ctl.glide);
      if (ctl.run) ctl.run.follow = false;
      const from = { x: camera.state.cx, y: camera.state.cy };
      const goal = { ...from };
      camera.centerOn({ x: point[0], y: point[1] });
      goal.x = camera.state.cx;
      goal.y = camera.state.cy;
      camera.state.cx = from.x;
      camera.state.cy = from.y;
      if (reduced() || typeof requestAnimationFrame !== "function") {
        camera.centerOn({ x: goal.x, y: goal.y });
        schedule();
        return;
      }
      let begin = null;
      const step = (time) => {
        begin = begin === null ? time : begin;
        const share = Math.min((time - begin) / GLIDE_MS, 1);
        const eased = VIAJE_MAPA.suave(share);
        camera.centerOn({ x: from.x + (goal.x - from.x) * eased, y: from.y + (goal.y - from.y) * eased });
        flush();
        if (share < 1) ctl.glide = requestAnimationFrame(step);
      };
      ctl.glide = requestAnimationFrame(step);
    }
    ctl.glideTo = glideTo;

    wireDrag(ctl);
    wireTaps(ctl);
    wireWatch(ctl, flush, schedule, () => show(ctl.mode));
    /** A new version of the same trip: the box, the mode and the camera stay; only what the trip says is built again. */
    ctl.refresh = (nextTrip, nextOps) => {
      const view = { x: camera.state.cx, y: camera.state.cy };
      const mode = ctl.mode;
      ctl.trip = nextTrip;
      ctl.ops = nextOps;
      ctl.signature = signatureOf(nextTrip, nextOps);
      ctl.built = {};
      ctl.setRun();
      if (mode === "near") ctl.nearView = view;
      show(mode);
      if (mode === "near") {
        camera.centerOn(view);
        flush();
        wake(camera.viewBox(), true);
      }
      refreshButtons();
    };
    ctl.dispose = () => {
      cancelAnimationFrame(ctl.frame);
      cancelAnimationFrame(ctl.glide);
      ctl.haltRun();
      ctl.stopDance();
      if (ctl.runWatcher) ctl.runWatcher.disconnect();
      (ctl.observers || []).forEach((observer) => observer.disconnect());
    };
    ctl.setRun();
    show(ops.whole ? "far" : "near");
    refreshButtons();
    return ctl;
  }

  /** The map of one piece of the trip: the same layers as the big map, fitted in its frame, not dragged (a swipe on it scrolls the
   *  page). It is built when it comes near the screen and rests (`mg-lejos`) when it leaves. */
  function createPiece(trip, piece, ops) {
    const scene = scenes[trip.pais];
    const pieceOf = (whole) => ({ ...whole, pieza: piece, etapas: whole.etapas.filter((e) => e.pieza === piece) });
    let pieceTrip = pieceOf(trip);
    const ctl = { trip, scene, ops, piece, mode: "piece", built: null, signature: pieceSignatureOf(trip, ops, piece), dragged: false };
    const world = h("div", { class: "mg-mundo" });
    const label = T("sitio.viaje.orden.mapa_pieza", { n: piece + 1 });
    const box = h("div", { class: "mg-caja mg-pieza", role: "group", "aria-label": label }, world);
    Object.assign(ctl, { box, world });
    const proxy = { estado: { sel: null }, tocar: (...args) => ctl.ops.tocar(...args),
      get corredor() { return ctl.ops.corredor; }, get grupo() { return ctl.ops.grupo; } };
    const finish = (built, width) => {
      built.items.forEach((item) => item.element.classList.remove("mg-rest"));   // all of it is inside the frame: nothing rests
      world.replaceChildren(built.fixed, built.layer);
      world.style.width = `${built.built.geo.world.w}px`;
      world.style.height = `${built.built.geo.world.h}px`;
      ctl.built = built;
      ctl.width = width;
      ctl.building = false;
      ctl.setSel(ctl.ops.estado.sel);
    };
    const stepsNow = () => {
      const width = box.clientWidth || BOX_SIZE[0];
      return [buildSteps(pieceTrip, scene, PIECE, [width, Math.round(width * PIECE_RATIO)], proxy), width];
    };
    ctl.build = () => {
      const [steps, width] = stepsNow();
      finish(steps.map((step) => step()).pop(), width);
    };
    // coming near the screen while the page scrolls: a step per frame, so the scroll never has all of it in one frame
    ctl.buildSoon = () => {
      if (ctl.built || ctl.building) return;
      ctl.building = true;
      ctl.token = (ctl.token || 0) + 1;
      const token = ctl.token;
      const [steps, width] = stepsNow();
      buildSpread(steps, (built) => { if (ctl.token === token) finish(built, width); });
    };
    ctl.setSel = (id) => markSelected(ctl.built, id);
    /** A new version of the same trip: rebuilt in place when it was already built, else it keeps waiting to come near the screen. */
    ctl.refresh = (nextTrip, nextOps) => {
      ctl.trip = nextTrip;
      ctl.ops = nextOps;
      pieceTrip = pieceOf(nextTrip);
      ctl.signature = pieceSignatureOf(nextTrip, nextOps, piece);
      if (ctl.built) ctl.build();
      else if (ctl.building) {   // the one being built is of the old version: start again
        ctl.building = false;
        ctl.buildSoon();
      }
    };
    wireTaps(ctl);
    ctl.observers = [];
    if (typeof IntersectionObserver === "function") {
      const seen = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && !ctl.built) ctl.buildSoon();
          box.classList.toggle("mg-lejos", !entry.isIntersecting);
        });
      }, { rootMargin: "200px 0px" });
      seen.observe(box);
      ctl.observers.push(seen);
    } else {
      ctl.build();
    }
    if (typeof ResizeObserver === "function") {
      const resized = new ResizeObserver(() => {
        const next = box.clientWidth || 0;
        if (ctl.built && next && Math.abs(next - ctl.width) >= 2) ctl.build();
      });
      resized.observe(box);
      ctl.observers.push(resized);
    }
    ctl.dispose = () => {
      ctl.token = (ctl.token || 0) + 1;
      ctl.observers.forEach((observer) => observer.disconnect());
    };
    return ctl;
  }

  /** The map of piece `piece` of `trip`: the one already built when nothing changed (the page is repainted on every tap), else new. */
  function pieza(trip, piece, ops) {
    const saved = ops.estado.pieza;
    if (saved && saved.signature === pieceSignatureOf(trip, ops, piece)) {
      saved.ops = ops;
      saved.setSel(ops.estado.sel);
      return saved;
    }
    if (saved && shapeOf(saved.trip) === shapeOf(trip)) {
      saved.refresh(trip, ops);
      saved.setSel(ops.estado.sel);
      return saved;
    }
    if (saved) saved.dispose();
    const ctl = createPiece(trip, piece, ops);
    ops.estado.pieza = ctl;
    ctl.setSel(ops.estado.sel);
    MAPA_GRANDE.ultimoPieza = ctl;
    return ctl;
  }

  /** A finger on the near map moves the window in any direction; past the vertical limit and a dead margin the page takes it. */
  function wireDrag(ctl) {
    const { box, camera } = ctl;
    const { handoffStep, pageCanScroll, vibrateHandoff, glidePage, sinMovimiento } = VIAJE_MAPA;
    let start = null;
    box.addEventListener("pointerdown", (e) => {
      if (ctl.mode !== "near" || e.button) return;
      start = { x: e.clientX, y: e.clientY, id: e.pointerId, moving: false, speed: 0, at: e.timeStamp || 0,
        handoff: { sign: 0, spent: 0, handed: false } };
    });
    box.addEventListener("pointermove", (e) => {
      if (!start || e.pointerId !== start.id) return;
      const dx = e.clientX - start.x;
      const dy = e.clientY - start.y;
      if (!start.moving) {
        if (Math.hypot(dx, dy) < DRAG_PX) return;
        start.moving = true;
        ctl.dragged = true;
        if (ctl.run) ctl.run.follow = false;   // the person moves the window: it no longer goes with the runners
        cancelAnimationFrame(ctl.glide);
        if (typeof MAPA_VIDA !== "undefined") MAPA_VIDA.close();
        if (box.setPointerCapture) {
          try { box.setPointerCapture(e.pointerId); } catch (x) { /* no capture: it goes on through the box */ }
        }
      }
      start.x = e.clientX;
      start.y = e.clientY;
      if (start.handoff.handed) {
        const followed = handoffStep(start.handoff, { dy, overshoot: 0, canScroll: pageCanScroll });
        window.scrollBy(0, followed.scroll);
        const elapsed = (e.timeStamp || 0) - start.at;
        start.at = e.timeStamp || 0;
        if (elapsed > 0) start.speed = followed.scroll / elapsed;
        return;
      }
      const before = camera.state.cy;
      camera.panBy(dx, dy);
      ctl.schedule();
      const moved = (before - camera.state.cy) * camera.state.zoom;
      const upright = Math.abs(dy) > Math.abs(dx);   // a sideways drag that drifts a little is still the map's
      if (e.pointerType !== "touch" || !upright) return;
      const notFollowed = dy - moved;
      const overshoot = Math.abs(notFollowed) <= Math.abs(dy) && notFollowed * dy > 0 ? notFollowed : 0;
      const result = handoffStep(start.handoff, { dy, overshoot, canScroll: pageCanScroll });
      start.handoff = result.state;
      if (result.vibrate) vibrateHandoff();
      if (result.scroll) window.scrollBy(0, result.scroll);
    });
    box.addEventListener("pointerup", (e) => {
      const done = start;
      start = null;
      if (ctl.dragged) setTimeout(() => { ctl.dragged = false; }, 0);   // the click that follows a drag is not a tap
      if (!done || !done.handoff.handed || e.pointerId !== done.id || sinMovimiento()) return;
      const rested = (e.timeStamp || 0) - done.at > 80;
      if (!rested && Math.abs(done.speed) > 0.02) glidePage(done.speed);
    });
    box.addEventListener("pointercancel", () => { start = null; });
    VIAJE_MAPA.holdGesture(box);
  }

  /** Taps on an animal: the reaction of `mapa_vida` and its balloon. Taps on a stage are its own button's. */
  function wireTaps(ctl) {
    const { box } = ctl;
    box.addEventListener("click", (e) => {
      if (ctl.dragged) {
        e.stopPropagation();
        return;
      }
      const node = e.target && e.target.closest ? e.target.closest(".mv-react") : null;
      if (!node || typeof MAPA_VIDA === "undefined") return;
      e.stopPropagation();
      MAPA_VIDA.showPlace(box, null, node, { dato: node.mgFact || "" }, null);
    }, true);
    box.addEventListener("keydown", (e) => {
      const node = e.target && e.target.closest ? e.target.closest(".mv-react") : null;
      if (!node || (e.key !== "Enter" && e.key !== " ") || typeof MAPA_VIDA === "undefined") return;
      e.preventDefault();
      MAPA_VIDA.showPlace(box, null, node, { dato: node.mgFact || "" }, null);
    });
    // a focused thing brings the window to it (the browser must not scroll the frame itself)
    box.addEventListener("focusin", (e) => {
      const button = e.target && e.target.closest ? e.target.closest(".vo-nodo") : null;
      if (!button || ctl.mode !== "near") return;
      const [x, y] = [Number(button.dataset.x), Number(button.dataset.y)];
      const view = ctl.camera.viewBox();
      const inside = x > view.x + 40 && x < view.x + view.w - 40 && y > view.y + 40 && y < view.y + view.h - 40;
      if (!inside) ctl.glideTo([x, y]);
    });
    box.addEventListener("scroll", () => { box.scrollTop = 0; box.scrollLeft = 0; });
  }

  /** The map rests when it is out of the page's window, and follows the size of its frame. */
  function wireWatch(ctl, flush, schedule, rebuild) {
    const { box, camera } = ctl;
    ctl.observers = [];
    if (typeof IntersectionObserver === "function") {
      const seen = new IntersectionObserver((entries) => {
        entries.forEach((entry) => box.classList.toggle("mg-lejos", !entry.isIntersecting));
      });
      seen.observe(box);
      ctl.observers.push(seen);
    }
    if (typeof ResizeObserver === "function") {
      let width = 0;
      let height = 0;
      const resized = new ResizeObserver(() => {
        const next = box.clientWidth || 0;
        const nextHeight = ctl.ops.frame ? box.clientHeight : 0;   // the usual frame follows its width alone
        if (!next || (Math.abs(next - width) < 2 && Math.abs(nextHeight - height) < 2)) return;
        const first = width === 0;
        width = next;
        height = nextHeight;
        if (first && ctl.placeSummary) ctl.placeSummary();   // now the real width is known
        const { frame } = ctl.ops;
        const asBuilt = !frame || (Math.abs(next - frame[0]) < 2 && Math.abs(nextHeight - frame[1]) < 2);
        if (first && asBuilt) return;
        if (frame) {   // the room around the route is measured from the frame: both views are built again
          ctl.built = {};
          rebuild();
          return;
        }
        camera.resize(...ctl.frameSize());
        if (ctl.mode === "far") {
          delete ctl.built.far;
          rebuild();
        }
        schedule();
      });
      resized.observe(box);
      ctl.observers.push(resized);
    }
  }

  /** The big map of `trip`: the one already built when the trip has not changed (the page is repainted on every tap), else a new one. */
  function obtener(trip, ops) {
    let saved = ops.estado.grande;
    const signature = signatureOf(trip, ops);
    if (saved && String(saved.ops.frame) !== String(ops.frame)) {   // another place to fill: another map
      saved.dispose();
      saved = null;
    }
    if (saved && saved.signature === signature) {
      saved.ops = ops;
      saved.setSel(ops.estado.sel);
      saved.kick();   // the fresh answer may say the same as the copy: what was waiting for it goes on
      return saved;
    }
    if (saved && shapeOf(saved.trip) === shapeOf(trip)) {
      saved.refresh(trip, ops);
      saved.setSel(ops.estado.sel);
      return saved;
    }
    if (saved) saved.dispose();
    const ctl = create(trip, ops);
    ops.estado.grande = ctl;
    ctl.setSel(ops.estado.sel);
    MAPA_GRANDE.ultimo = ctl;
    return ctl;
  }

  return { registrar, tiene, obtener, pieza, plan, artOf, geometry, seeded, insidePolygon, landTest, overlaps, sampleLines, awakeIndexes,
    createPlanner, homeView, newStretches, alongStretches, squadOf, runClock, townPassed, summarySpot,
    ultimo: null, ultimoPieza: null, NEAR, FAR, PIECE, BOX_SIZE,
    WAKE_MARGIN, scenes };
})();
