// The script of the animated summary of a trip (object `RESUMEN_GUION`, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 11): camera, km against
// time, titles, taps and length. Pure: no DOM and no texts (it names the i18n keys and the numbers; resumen_viaje.js writes them), so node
// runs it (`geography` asks VIAJE_ORDEN, which is pure too).
// Times, camera and words come from the approved sample (docs/muestras/resumen/plantilla.html, `CASES`).
// Map units: the whole route fits a world `FULL` wide. Screen: a phone picture `SCREEN` px wide, whatever its real size.
const RESUMEN_GUION = (() => {
  const SCREEN = 360, FULL = 400;
  const VIEW_RATIO = (640 * 0.73) / 360;   // height / width of the map part of the picture
  const MIDDLE = 0.56;   // where the centre of the camera falls, from the top: the title takes the upper part
  const HIGH = SCREEN * VIEW_RATIO;
  const NARROWEST = 48;
  const FOLLOW = 125, FOLLOW_LONG = 170;   // width of the camera that goes with the runners (a long piece: a bit more)
  const SIZE_FAR = 46, SIZE_NEAR = 76;   // height of the runners on screen, px (their drawing is 75 high)
  const NAMED = 3;   // with more people than this the title counts them instead of naming them

  // Length, taps and the fixed times of each version. `cities` is for the next phase: when the city of the start and of the goal would be
  // on (`in` the camera goes in, `go` they run from, `out` it goes back to the route; `halt` they reach the ribbon).
  const VERSIONS = {
    empezando: { duration: 10.6, skips: [6, 8], running: [4.6, 7.65], party: null, card: null,
      cities: { salida: { stop: 0, in: [1.2, 3], count: true, go: 4.6, out: [6, 7.8] }, llegada: null } },
    mitad: { duration: 11.4, skips: [2.8, 6.7, 9.8], running: null, party: null, card: null,
      cities: { salida: { stop: 0, in: [-2, -1], go: 0.5, out: [1.2, 2.8] }, llegada: null } },
    llegando: { duration: 16, skips: [2.8, 8.4, 13.5], running: null, party: 8.2, card: { at: [12.4, 13.6], seal: 13.9 },
      cities: { salida: { stop: 0, in: [-2, -1], go: 0.5, out: [1.2, 2.8] }, llegada: { in: [6.9, 8.6], enter: 8.35, halt: 10.3 } } },
  };
  const STATES = { salida: "empezando", camino: "mitad", llegada: "llegando" };

  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
  const mix = (a, b, t) => a + (b - a) * t;
  const glide = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const out = (t) => 1 - Math.pow(1 - t, 3);
  /** Speeds up at the start, keeps one pace, slows down at the end. */
  const steady = (t) => {
    const edge = 0.1, pace = 1 / (1 - edge);
    if (t < edge) return (pace * t * t) / (2 * edge);
    if (t > 1 - edge) return 1 - (pace * (1 - t) * (1 - t)) / (2 * edge);
    return pace * (t - edge / 2);
  };

  /** Km at a time, following `run` = [[time, km], …]. */
  const kmAt = (run, time) => {
    const next = run.findIndex((point) => point[0] > time);
    if (next < 0) return run[run.length - 1][1];
    if (next === 0) return run[0][1];
    const [from, to] = [run[next - 1], run[next]];
    return mix(from[1], to[1], steady((time - from[0]) / (to[0] - from[0])));
  };

  /** The point of `line` = [[x, y, km], …] at `km`, and the index of the last point before it. */
  const pointAt = (line, km) => {
    let i = 1;
    while (i < line.length - 1 && line[i][2] < km) i++;
    const [a, b] = [line[i - 1], line[i] || line[i - 1]];
    const t = clamp((km - a[2]) / Math.max(b[2] - a[2], 1e-9), 0, 1);
    return { q: [mix(a[0], b[0], t), mix(a[1], b[1], t)], j: i - 1 };
  };
  /** The points of `line` between two kms, with the exact ends. */
  const stretch = (line, from, to) => {
    const [a, b] = [pointAt(line, from), pointAt(line, to)];
    return [a.q, ...line.slice(a.j + 1, b.j + 1).map((p) => [p[0], p[1]]), b.q];
  };

  const sameStop = (stop, km) => stop.sello && stop.km <= km + 1e-6;

  /** The stops as the map draws them. A town is only a dot. With `contar` the wide view shows the start and the goal, and the other stamps
   *  show up close, only the next one with its name. */
  const stopsOf = (d, whenAt) => d.paradas.map((stop, index) => {
    const goal = index === d.paradas.length - 1;
    const town = !!index && !goal && !stop.sello;
    const always = !index || goal || (!town && !d.contar);
    const close = !always && !town;
    const named = always ? !town : close && !!d.sigue && d.sigue.nombre === stop.nombre;
    return { index, goal, town, always, close, named, km: stop.km, dibujo: stop.dibujo, sello: !!stop.sello,
      nombre: stop.nombre.replace(/ de Compostela$/, ""), when: index ? whenAt(stop.km) : Infinity };
  });

  // ---------- titles ----------

  const say = (key, vars = {}) => ({ key: `sitio.resumen.${key}`, vars });
  /** «Llevamos» in a group, «Llevo» alone. */
  const mine = (d, ours, own, vars) => say(d.grupo ? ours : own, vars);
  const whoLine = (d) => {
    if (!d.grupo) return d.viaje ? { text: d.viaje } : null;
    const count = d.corredores.length + (d.resto || 0);
    const names = d.reparto.map((share) => share.nombre).filter(Boolean);
    return count <= NAMED && names.length === count ? { names } : say("personas", { n: count });
  };
  /** A circuit piece starts where it ends: then it is called by the trip. */
  const wayTitle = (d) => (d.origen.nombre === d.meta.nombre ? say("viaje", { viaje: d.viaje })
    : say("de_a", { origen: d.origen.nombre, meta: d.meta.nombre }));
  const stopsLine = (d) => {
    const n = d.paradas.filter((stop) => stop.sello).length;
    return say(n === 1 ? "parada_1" : "paradas", { n });
  };
  const next = (d) => d.sigue || { nombre: d.meta.nombre, faltan: d.faltan_meta };

  /** «Ya pasamos por X», or with many stops how many so far; only the ones that fit between the fixed titles. */
  const passedTitles = (d, stops, version, fixed) => {
    if (version === "empezando") return [];
    const after = fixed.map((cue) => cue[0]).filter((time) => time > 0);
    const [first, limit] = [after[0], after[1]];
    let count = 0;
    const cues = [];
    stops.forEach((stop) => {
      if (!stop.index || stop.goal || !stop.sello) return;
      count += 1;
      if (!(stop.when >= first + 0.4 && stop.when <= limit - 0.4)) return;
      const title = !d.contar ? mine(d, "ya_pasamos", "ya_pase", { lugar: stop.nombre })
        : mine(d, count === 1 ? "ya_1_grupo" : "ya_n_grupo", count === 1 ? "ya_1" : "ya_n", { n: count });
      cues.push([stop.when, title, null]);
    });
    return cues.filter((cue, i) => i === cues.length - 1 || cues[i + 1][0] - cue[0] >= 0.6);
  };

  /** Titles [time, title, detail] and the panel below [time, number, line] of each version. */
  const wordsOf = (d, stops, version) => {
    const way = wayTitle(d), who = whoLine(d);
    const whole = say("total", { total: d.total });
    const km = (key, ownKey, vars) => mine(d, key, ownKey, vars);
    const left = say("salimos_de", { lugar: d.origen.nombre });
    const start = mine(d, "salimos_de", "sali_de", left.vars);
    if (version === "empezando") {
      const first = next(d), atGoal = first.nombre === d.meta.nombre;
      return {
        top: [[0, way, stopsLine(d)], [2.1, say("lugar", { lugar: d.origen.nombre }), who], [4.6, km("arrancamos", "arranco"), who],
          [7.2, say(atGoal ? "la_meta" : "primera_parada", { lugar: first.nombre }), who]],
        low: [[0, whole, km("juntos", "por_recorrer")],
          [7.2, say("faltan", { faltan: first.faltan }), say("para_llegar", { lugar: first.nombre })]],
      };
    }
    const walked = km("llevamos", "llevo", { km: null });
    if (version === "mitad") {
      const ahead = next(d);
      const soFar = km("llevamos_de", "llevo_de", { avance: d.km, total: d.total });
      const rest = say("faltan_para", { faltan: d.faltan_meta, lugar: d.meta.nombre });
      return {
        top: [[0, way, who], [2.2, start, null], [6.6, km("vamos_para", "voy_para", { lugar: ahead.nombre }), null], [9.5, way, "people"]],
        low: [[0, whole, stopsLine(d)], [1.8, walked, null],
          [6.6, say("faltan", { faltan: ahead.faltan }), say("para", { lugar: ahead.nombre })], [9.5, soFar, rest]],
      };
    }
    const done = km("juntos_fin", "solo_fin", { total: d.total });
    return {
      top: [[0, way, who], [2.2, start, null], [7.6, say("ya_se_ve"), null],
        [8.8, km("llegamos", "llegue", { lugar: d.meta.nombre }), "people"]],
      low: [[0, whole, stopsLine(d)], [1.8, walked, null], [8.8, done, who]],
    };
  };

  const last = (cues, time) => cues.filter((cue) => cue[0] <= time).pop() || cues[0];

  // ---------- the camera ----------

  /** A frame of the camera: {w, follow} or {w, cx, cy} (a stretch of the route, or all of it). */
  const frameOf = (line, key) => {
    if (key.follow) return { w: key.follow, follow: true };
    const points = key === "full" ? line : stretch(line, key[0], key[1]);
    const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const w = key === "full" ? FULL : clamp(Math.max((x1 - x0) / 0.56, (y1 - y0) / (0.36 * VIEW_RATIO)), NARROWEST, FULL);
    return { w, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
  };

  /** The frames of the camera in time: [[time, frame]]. */
  const cameraOf = (d, line, version) => {
    if (version !== "mitad") return [{ time: 0, ...frameOf(line, "full") }];
    const before = d.paradas.filter((stop) => sameStop(stop, d.km)).pop();
    let from = before ? before.km : 0;
    if (d.antes !== null && d.antes !== undefined) from = Math.min(from, d.antes);
    const to = Math.min(d.total, d.km + next(d).faltan);
    const follow = { follow: d.contar ? FOLLOW_LONG : FOLLOW };
    return [[0, follow], [5, follow], [6.6, [from, to]], [8.6, [from, to]], [9.9, "full"]]
      .map(([time, key]) => ({ time, ...frameOf(line, key) }));
  };

  /** Between two frames: the width changes by ratio, so it feels steady, and the centre goes along with it. */
  const between = (a, b, k, here) => {
    const w = Math.exp(mix(Math.log(a.w), Math.log(b.w), k));
    const slide = Math.abs(a.w - b.w) < 1 ? k : (w - a.w) / (b.w - a.w);
    const centre = (frame) => (frame.follow ? here : [frame.cx, frame.cy]);
    const [ca, cb] = [centre(a), centre(b)];
    return { w, cx: mix(ca[0], cb[0], slide), cy: mix(ca[1], cb[1], slide) };
  };

  // ---------- names on the map ----------

  const overlaps = (a, b) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;
  /** Where the name of each named stop goes, from its dot, in screen px: {index: {dx, dy}}. No name lies on another one; a stop with no
   *  free spot keeps no name. Decided on the whole route: closer in, the places only get farther apart. */
  const placeNames = (stops, screen) => {
    const drawings = stops.filter((stop) => stop.always).map((stop) => {
      const [x, y] = screen[stop.index];
      return { x0: x - 18, x1: x + 18, y0: y - 34, y1: y + 6 };
    });
    const taken = [], spots = {};
    const order = [...stops].filter((stop) => stop.named).sort((a, b) => (b.goal || !b.index) - (a.goal || !a.index));
    order.forEach((stop) => {
      const [x, y] = screen[stop.index];
      const half = stop.nombre.length * 4 + 4;
      const tries = [[0, 22], [0, -46], [half + 12, 4], [-half - 12, 4], [0, 38], [0, -62], [half + 12, -18], [-half - 12, -18], [0, 56]]
        .map(([dx, dy]) => ({ dx: clamp(x + dx, half + 4, SCREEN - half - 4) - x, dy }));
      const box = ({ dx, dy }) => ({ x0: x + dx - half, x1: x + dx + half, y0: y + dy - 12, y1: y + dy + 4 });
      const free = (spot, list) => !list.some((other) => overlaps(box(spot), other));
      const spot = tries.find((one) => free(one, taken) && free(one, drawings)) || tries.find((one) => free(one, taken));
      if (!spot) return;
      taken.push(box(spot));
      spots[stop.index] = spot;
    });
    return spots;
  };

  /** The route and the coast on the map: {line: [[x, y, km]], coast: [[x, y]]}. The curves and the projection of the trip's own map
   *  (`VIAJE_ORDEN`), with the route inside the part of the picture that neither the title nor the panel covers. */
  const geography = (d) => {
    const route = VIAJE_ORDEN.lineaDe({ id: `${d.pais}-${d.meta.nombre}`, salida: d.paradas[0], pueblos: d.paradas.slice(1) });
    const project = VIAJE_ORDEN.proyeccion(route.map((p) => [p[0], p[1]]), FULL, 390, 66, 45);
    return { line: route.map((p) => [...project(p[0], p[1]), p[2]]), coast: d.costa.map((p) => project(p[0], p[1])) };
  };

  // ---------- the script ----------

  /** The script of the answer `d` of /api/viaje/resumen. `line` = the route on the map, [[x, y, km], …] from km 0 to `d.total`;
   *  `body` = {x0, x1} = what the runners take to each side at scale 1 (`CORREDOR.caja`). */
  function de(d, { line, body = { x0: -30, x1: 30 } }) {
    const version = STATES[d.estado] || "mitad";
    const base = VERSIONS[version];
    const run = {
      empezando: [[0, 0]],
      mitad: [[0, 0], [1.8, 0], [6.7, d.km]],
      llegando: [[0, 0], [1.8, 0], [8.2, d.total]],
    }[version];
    const whenAt = (km) => {
      for (let time = 0; time <= base.duration; time += 0.02) if (kmAt(run, time) >= km - 0.01) return time;
      return Infinity;
    };
    const stops = stopsOf(d, whenAt);
    const words = wordsOf(d, stops, version);
    const titles = [...words.top, ...passedTitles(d, stops, version, words.top)].sort((a, b) => a[0] - b[0]);
    const cam = cameraOf(d, line, version);
    const closest = Math.min(...cam.map((frame) => frame.w));
    const whole = frameOf(line, "full");
    const wholeView = { x: 0, y: whole.cy - FULL * VIEW_RATIO * MIDDLE };
    const names = placeNames(stops, stops.map((stop) => {
      const q = pointAt(line, stop.km).q;
      return [((q[0] - wholeView.x) * SCREEN) / FULL, ((q[1] - wholeView.y) * SCREEN) / FULL];
    }));

    const textAt = (time) => {
      const top = last(titles, time), low = last(words.low, time);
      const km = kmAt(run, time);
      const fill = (text) => (text && text.vars && text.vars.km === null ? { ...text, vars: { km } } : text);
      return { title: top[1], detail: top[2], num: fill(low[1]), sub: low[2] };
    };

    const frameAt = (time) => {
      const km = kmAt(run, time);
      const moving = Math.abs(kmAt(run, time + 0.03) - km) > 0.001;
      const at = cam.findIndex((frame) => frame.time > time);
      const [from, to] = at < 0 ? [cam[cam.length - 1], cam[cam.length - 1]] : [cam[at - 1], cam[at]];
      const t = from === to ? 0 : glide((time - from.time) / (to.time - from.time));
      const here = pointAt(line, km).q;
      const { w, cx, cy } = between(from, to, t, here);
      const view = { x: clamp(cx - w / 2, 0, FULL - w), y: cy - w * VIEW_RATIO * MIDDLE, w, h: w * VIEW_RATIO };
      const px = w / SCREEN;   // map units per screen pixel: what is drawn on top keeps its size
      const zoomed = closest < FULL ? clamp(Math.log(FULL / w) / Math.log(FULL / closest), 0, 1) : 0;
      const party = base.party !== null && time >= base.party;
      const running = moving || (!!base.running && time >= base.running[0] && time < base.running[1]);
      const [ahead, back] = [pointAt(line, Math.min(d.total, km + d.total * 0.005)).q, pointAt(line, Math.max(0, km - d.total * 0.005)).q];
      const size = mix(SIZE_FAR, SIZE_NEAR, zoomed) / 75;
      const x = clamp((here[0] - view.x) / px, 4 - body.x0 * size, SCREEN - 4 - body.x1 * size);
      const y = clamp((here[1] - view.y) / px - 3, 75 * size, HIGH - 4);
      return { km, view, px, zoomed, moving, running, party, runner: { x, y, size, side: ahead[0] < back[0] ? -1 : 1 } };
    };

    return { version, duration: base.duration, skips: base.skips, run, cam, stops, names, cities: base.cities, card: base.card,
      party: base.party, kmAt: (time) => kmAt(run, time), textAt, frameAt, cues: { top: titles, low: words.low },
      /** Where a tap jumps to: the next part; at the end, back to the start. */
      skipFrom: (time) => {
        if (time >= base.duration) return 0;
        const skip = base.skips.find((one) => one > time + 0.1);
        return skip === undefined ? base.duration : skip;
      } };
  }

  return { de, geography, kmAt, pointAt, stretch, steady, glide, out, clamp, mix, SCREEN, FULL, HIGH, VIEW_RATIO };
})();
