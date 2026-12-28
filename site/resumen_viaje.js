// The animated summary of a trip, full screen (object `RESUMEN`, docs/PLAN_POSTALES_Y_RESUMEN.md, phase 11): the route from its start,
// painted with each person's colour, the runners on it, the stamps that fall as they pass, a title above and the km below; the city of
// the start and of the goal (the scenes of escenas.js), the ribbon, the confetti and the postcard the picture closes into. What happens
// and when is `RESUMEN_GUION` (resumen_guion.js); here it is only painted, the server's words always as text nodes. Loaded on opening
// (`cargarResumen`) after DIBUJOS, CORREDOR, VIAJE_MAPA, VIAJE_ORDEN and ESCENAS.
const RESUMEN = (() => {
  const G = RESUMEN_GUION;
  const NAMES = 5;   // the names that show; the rest are counted, but every colour is on the road
  const SEAL_S = 0.45;
  const SLOW_FRAMES = 20, SLOW_MS = 40;   // a zoom whose first frames take longer than this makes the next ones a plain fade
  const CONFETTI = ["var(--viaje-esc-oro)", "var(--viaje-esc-rojo)", "var(--viaje-esc-caribe3)", "var(--viaje-esc-rosa2)",
    "var(--viaje-esc-caribe4)"];
  const CONFETTI_BITS = 64, CONFETTI_S = 4.2;
  let open = null;   // never two at once

  const still = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const svgEl = (tag, attrs = {}, parent = null) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (parent) parent.append(node);
    return node;
  };
  const set = (node, values) => { for (const key in values) node.setAttribute(key, values[key]); };
  const write = (node, text) => { if (node.textContent !== text) node.textContent = text; };
  const path = (points) => "M" + points.map((q) => `${q[0].toFixed(2)} ${q[1].toFixed(2)}`).join("L");

  // ---------- words ----------

  const kms = (value) => U.cuanto(value);
  /** A text of the script: {key, vars} with raw distances, {text} as it comes, {names}. */
  const words = (item) => {
    if (!item) return "";
    if (item.text !== undefined) return item.text;
    if (item.names) {
      const all = item.names;
      return all.length < 2 ? all.join("") : T("sitio.postal.firma_y", { a: all.slice(0, -1).join(", "), b: all[all.length - 1] });
    }
    const vars = { ...item.vars };
    for (const key of ["km", "faltan"]) if (typeof vars[key] === "number") vars[key] = kms(vars[key]);
    if (typeof vars.total === "number") {
      // what is left = the total minus what the line above says
      if (typeof vars.faltan_de === "number") vars.faltan = U.restante(vars.faltan_de, vars.total);
      if (typeof vars.avance === "number") vars.avance = U.avance(vars.avance, vars.total);
      vars.total = U.total(vars.total);
    }
    return T(item.key, vars);
  };

  const colour = (d, share) => (d.grupo ? DIBUJOS.col(`g${share.color}`) : "var(--accent)");
  /** Who did how much, each one with their colour; past `NAMES` they are counted, and colour 0 is everybody else. */
  const legend = (d) => {
    const named = d.reparto.filter((share) => share.color !== 0);
    const chip = (share, text) => h("span", { style: `--c:${colour(d, share)}` }, text);
    const amount = (share) => `${kms(share.km)} ${U.label()}`;
    const list = named.slice(0, NAMES).map((share) => chip(share, [share.nombre, amount(share)].filter(Boolean).join(" ")));
    if (named.length > NAMES) list.push(h("b", {}, T("sitio.resumen.y_mas", { n: named.length - NAMES })));
    d.reparto.filter((share) => share.color === 0).forEach((share) => {
      list.push(chip(share, `${T("sitio.resumen.los_demas")} ${amount(share)}`));
    });
    return list;
  };

  // ---------- the map ----------

  const seal = (drawing) => `<circle r="24" fill="var(--surface)" stroke="var(--accent)" stroke-width="3.5"/>`
    + `<circle r="19.5" fill="none" stroke="var(--accent)" stroke-width="1"/>`
    + `<g transform="translate(0 13) scale(.56)">${DIBUJOS.dib(drawing)}</g>`;

  const land = (svg, coast) => {
    svgEl("rect", { x: -1200, y: -1200, width: 2800, height: 2800, fill: "var(--viaje-mar)" }, svg);
    if (coast.length < 3) return;
    // strokes in screen pixels, so the shore looks the same at any zoom
    const shore = { d: `${path(coast)}Z`, fill: "var(--viaje-tierra)", "stroke-linejoin": "round", "vector-effect": "non-scaling-stroke" };
    svgEl("path", { ...shore, stroke: "var(--viaje-mar2)", "stroke-width": 20 }, svg);
    svgEl("path", { ...shore, stroke: "var(--viaje-orilla)", "stroke-width": 8 }, svg);
    svgEl("path", { ...shore, stroke: "none" }, svg);
  };

  /** The runners as the postcard draws them: in a group each one with their colour and the person second, not at the edge. */
  const lineUp = (d) => {
    const group = d.corredores.length > 1;
    const list = d.corredores.map((c) => ({
      yo: c.yo, viste: c.viste, foto: c.foto, ...(group ? { color: DIBUJOS.col(`g${c.color}`) } : {}),
    }));
    if (group) list.splice(1, 0, list.shift());
    return list;
  };

  // ---------- the cities, the ribbon and the confetti ----------

  /** The scene of a city inside the map, hidden, with the soft edge it has while it comes in. */
  const cityOf = (d, city, stop, svg, index) => {
    const id = `resumen-orilla-${index}`;
    const holder = svgEl("g", { class: `resumen-ciudad resumen-${city.id}`, visibility: "hidden" }, svg);
    const defs = svgEl("defs", {}, holder);
    const fade = svgEl("radialGradient", { id, gradientUnits: "userSpaceOnUse", cy: G.CITY_Y }, defs);
    const core = svgEl("stop", { "stop-color": "white" }, fade);
    svgEl("stop", { offset: 1, "stop-color": "white", "stop-opacity": 0 }, fade);
    const mask = svgEl("mask", { id: `${id}-m`, maskUnits: "userSpaceOnUse", x: -200, y: -300, width: 800, height: 1000 }, defs);
    svgEl("rect", { x: -200, y: -300, width: 800, height: 1000, fill: `url(#${id})` }, mask);
    const inside = svgEl("g", {}, holder);
    const sky = svgEl("rect", { x: 0, y: -300, width: 400, height: 301 }, inside);   // the sky goes on above the scene
    const [scene, generic] = city.id === "salida" ? [d.escena_salida, "salida"] : [d.escena_llegada, "llegada"];
    const paint = ESCENAS.fondo(scene || generic, generic)(inside, { arte: DIBUJOS.dib(stop.dibujo), nombre: stop.nombre });
    const tone = inside.querySelector("stop"), wall = inside.querySelectorAll("rect")[1];
    set(sky, { fill: tone ? tone.getAttribute("stop-color") : (wall && wall.getAttribute("fill")) || "var(--viaje-mar)" });
    return { ...city, holder, inside, fade, core, url: `url(#${id}-m)`, paint };
  };

  /** The finish line across the road: the far pole goes behind the runners and the near one in front, so they run between the two.
   *  `x`: where it crosses the road. Returns move(open, time): the ribbon whole (0) or broken (1). */
  const finishLine = (behind, front, x, dir) => {
    const poles = [
      { parent: behind, cls: "lejos", shift: 20, top: 262, foot: 352, knot: 298 },
      { parent: front, cls: "cerca", shift: -20, top: 284, foot: 386, knot: 322 },
    ];
    const halves = poles.map(({ parent, cls, shift, top, foot, knot }) => {
      const px = x + shift * dir;
      const g = svgEl("g", { class: `resumen-palo resumen-${cls}` }, parent);
      svgEl("path", { d: `M${px} ${top}V${foot}`, stroke: "var(--viaje-mono-halo)", "stroke-width": 4, "stroke-linecap": "round" }, g);
      const strands = [["var(--viaje-esc-blanco)", 7.5], ["var(--viaje-esc-rojo)", 5.5]].map(([stroke, width]) => svgEl("path", {
        class: "resumen-liston", fill: "none", stroke, "stroke-width": width, "stroke-linecap": "round" }, g));
      return (open, time) => {   // whole: each half reaches the middle; broken: it hangs from its pole and waves
        const wave = Math.sin(time * 7 + shift) * 5 * open;
        const end = [G.mix(x, px + dir * 7 + wave, open), G.mix(310, knot + 30, open)];
        const bend = [G.mix((px + x) / 2, px + dir * 9 - wave, open), G.mix((knot + 310) / 2 + 2, knot + 12, open)];
        const shape = `M${px} ${knot}Q${bend.join(" ")} ${end.join(" ")}`;
        strands.forEach((strand) => set(strand, { d: shape }));
      };
    });
    return (open, time) => halves.forEach((move) => move(open, time));
  };

  /** Confetti thrown from both sides, in screen px: paint(seconds since the ribbon breaks). A fixed number of pieces, and it stops. */
  const confetti = (parent) => {
    const bits = Array.from({ length: CONFETTI_BITS }, (_, i) => ({
      node: svgEl("rect", { x: -3.5, y: -5.5, width: 7, height: 11, rx: 1.5, fill: CONFETTI[i % 5], opacity: 0 }, parent),
      side: i % 2 ? 1 : -1, late: (i % 4) * 0.12, vx: 40 + ((i * 53) % 250), vy: 330 + ((i * 71) % 230) }));
    return (seconds) => bits.forEach((bit, i) => {
      const t = seconds - bit.late;
      if (t <= 0 || t > CONFETTI_S) {
        set(bit.node, { opacity: 0 });
        return;
      }
      const reach = (1 - Math.exp(-1.5 * t)) / 1.5;
      const x = (bit.side > 0 ? 366 : -6) - bit.side * bit.vx * reach + Math.sin(t * 4 + i) * 7;
      const y = 400 - bit.vy * 1.5 * reach + 115 * t * (1 - Math.exp(-1.2 * t));
      const flip = (Math.cos(t * 6 + i) * 0.5 + 0.6).toFixed(2);
      set(bit.node, { opacity: G.clamp((CONFETTI_S - t) * 2, 0, 1),
        transform: `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${(t * 200 + i * 47).toFixed(0)}) scale(${flip} 1)` });
    });
  };

  // ---------- the postcard ----------

  /** The paper and the stamp of the arrival; returns paint(seconds): the picture closes into the card and the stamp falls on it. */
  const closing = (d, script, view, photo) => {
    const card = script.card;
    if (!card) return () => {};
    const goal = script.stops[script.stops.length - 1];
    let paper = null;
    if (card.at) {
      paper = h("div", { class: "resumen-papel" }, h("p", {}, words(card.text)));
      view.classList.add("resumen-con-postal");
      view.append(paper, photo);   // the picture stays over the paper
    }
    const stamp = h("div", { class: `resumen-timbre${card.at ? "" : " resumen-suelto"}` });
    const drawing = svgEl("svg", { viewBox: "-27 -27 54 54", "aria-hidden": "true" }, stamp);
    drawing.innerHTML = seal(goal.dibujo);
    view.append(stamp);
    return (time) => {
      if (paper) {
        const p = G.glide(G.clamp((time - card.at[0]) / (card.at[1] - card.at[0]), 0, 1));
        const unit = (value) => `${((value * p) / 3.6).toFixed(2)}cqw`;
        photo.style.clipPath = p > 0 ? `inset(${unit(205)} ${unit(30)} ${unit(10)} ${unit(30)} round ${unit(6)})` : "none";
        photo.style.transform = p > 0 ? `translateY(${unit(-66)})` : "none";
        paper.style.opacity = String(G.clamp(p * 2 - 1, 0, 1));
      }
      const drop = G.clamp((time - card.seal) / 0.5, 0, 1), fall = G.out(drop);
      stamp.style.opacity = String(G.clamp(drop * 2.5, 0, 1));
      stamp.style.transform = `rotate(${-10 + (1 - fall) * 24}deg) scale(${2.4 - 1.4 * fall})`;
    };
  };

  /** Draws the map once; returns paint(seconds, fade), which answers the frame painted. */
  const build = (d, script, geo, svg) => {
    const { line, coast } = geo;
    land(svg, coast);
    const ahead = svgEl("path", { d: path(line), fill: "none", stroke: "var(--viaje-falta)", "stroke-linecap": "round" }, svg);
    const fresh = svgEl("path", { fill: "none", stroke: "var(--viaje-i3)", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
    const edge = svgEl("path", { fill: "none", stroke: "var(--viaje-camino)", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
    let sum = 0;
    const pieces = d.reparto.map((share) => {
      const from = sum;
      sum += share.km;
      const ends = d.grupo ? "butt" : "round";
      const attrs = { fill: "none", stroke: colour(d, share), "stroke-linecap": ends, "stroke-linejoin": "round" };
      return { from, to: sum, color: colour(d, share), path: svgEl("path", attrs, svg) };
    });
    const joints = pieces.slice(1).map((piece) => ({ at: piece.from, dot: svgEl("circle", { fill: "var(--surface)" }, svg) }));

    const stops = script.stops.map((stop) => {
      const g = svgEl("g", {}, svg);
      const dot = svgEl("circle", { r: stop.town ? 3.5 : stop.always ? 6 : 4.5, stroke: "var(--surface)", "stroke-width": 2 }, g);
      const picture = svgEl("g", {}, g), stamp = svgEl("g", {}, g);
      if (!stop.town) {
        picture.innerHTML = `<g transform="translate(0 -8) scale(${stop.goal ? 1 : 0.76})">${DIBUJOS.dib(stop.dibujo)}</g>`;
        if (stop.index) stamp.innerHTML = seal(stop.dibujo);
      }
      const spot = script.names[stop.index];
      let label = null;
      if (spot) {
        label = svgEl("text", { class: "resumen-rotulo", "text-anchor": "middle", x: spot.dx, y: spot.dy }, g);
        label.textContent = stop.nombre;
      }
      return { ...stop, q: G.pointAt(line, stop.km).q, g, dot, picture, stamp, label };
    });
    const goal = stops[stops.length - 1];
    const cities = script.cities.map((city, i) => cityOf(d, city, city.id === "salida" ? stops[0] : goal, svg, i));
    const arrival = cities.find((city) => city.halt);
    // the runners are one single set from start to end; the cities, the ribbon and the confetti go around it
    const front = svgEl("g", { class: "resumen-delante", visibility: "hidden" });
    const ribbon = arrival ? finishLine(arrival.inside, front, arrival.finish, arrival.dir) : null;
    const team = CORREDOR.peloton(svg, lineUp(d), d.resto || 0);
    const counter = svgEl("g", { class: "resumen-cuenta", opacity: 0 }, svg);
    svgEl("circle", { r: 34, fill: "var(--viaje-mono-halo)" }, counter);
    const digit = svgEl("text", { y: 14, "text-anchor": "middle" }, counter);
    svg.append(front);
    const party = svgEl("g", { class: "resumen-confeti" }, svg);
    const throwConfetti = arrival ? confetti(party) : null;

    return (time, fade) => {
      const frame = script.frameAt(time, fade);
      const { km, px, zoomed, view, runner } = frame;
      set(svg, { viewBox: [view.x, view.y, view.w, view.h].map((value) => value.toFixed(3)).join(" ") });
      set(ahead, { "stroke-width": 5 * px, "stroke-dasharray": `${px} ${11 * px}` });
      const walked = km > 0 ? path(G.stretch(line, 0, km)) : "";
      set(edge, { d: walked, "stroke-width": 10 * px });
      const news = d.antes !== null && d.antes !== undefined && km > d.antes + 1e-6;
      set(fresh, { d: news ? path(G.stretch(line, d.antes, km)) : "", "stroke-width": 17 * px });
      pieces.forEach((piece) => {
        const end = Math.min(piece.to, km);
        set(piece.path, { d: end > piece.from ? path(G.stretch(line, piece.from, end)) : "", "stroke-width": 5.5 * px });
      });
      joints.forEach((joint) => {
        const q = G.pointAt(line, joint.at).q;
        set(joint.dot, { cx: q[0], cy: q[1], r: km > joint.at ? 3.6 * px : 0 });
      });
      stops.forEach((stop) => {
        const on = !stop.index || time >= stop.when;
        const drop = G.clamp((time - stop.when) / SEAL_S, 0, 1), fall = G.out(drop);
        const shown = stop.always || stop.town ? 1 : zoomed;
        const stamped = on && stop.index > 0 && !stop.town;
        set(stop.g, { transform: `translate(${stop.q[0]} ${stop.q[1]}) scale(${px})` });
        set(stop.dot, { fill: on ? "var(--accent)" : "var(--surface)", opacity: shown });
        set(stop.picture, { opacity: stamped ? 0 : shown });
        const big = (2.5 - 1.5 * fall) * G.mix(0.72, 1, zoomed);
        set(stop.stamp, { opacity: stamped ? Math.min(1, drop * 2.5) * shown : 0,
          transform: `translate(0 ${G.mix(-25, -34, zoomed)}) rotate(${-8 + (1 - fall) * 24}) scale(${big})` });
        if (stop.label) set(stop.label, { opacity: shown });
      });
      const scene = frame.city;
      cities.forEach((city) => {
        if (!scene || scene.id !== city.id || scene.into <= 0) {
          set(city.holder, { visibility: "hidden" });
          return;
        }
        const onStreet = `translate(${view.x + (G.SCREEN / 2) * px} ${view.y + G.HIGH * G.MIDDLE * px}) scale(${scene.scale * px}) `
          + `translate(${-scene.middle} ${-G.CITY_Y})`;
        set(city.holder, { visibility: "visible", opacity: scene.opacity, transform: onStreet });
        set(city.fade, { cx: scene.middle, r: scene.radius });
        set(city.core, { offset: scene.core });
        if (scene.masked && !scene.plain) set(city.inside, { mask: city.url });
        else city.inside.removeAttribute("mask");
        city.paint(scene.ms);
        if (city === arrival) set(front, { transform: onStreet });
      });
      const atGoal = !!scene && !!arrival && scene.id === arrival.id && scene.into > 0;
      set(front, { visibility: atGoal ? "visible" : "hidden", opacity: atGoal ? G.clamp((scene.into - 0.5) * 4, 0, 1) : 0 });
      if (atGoal) ribbon(scene.open, time);
      if (frame.counter) {
        write(digit, String(frame.counter.digit));
        set(counter, { opacity: 1,
          transform: `translate(${view.x + (G.SCREEN / 2) * px} ${view.y + 208 * px}) scale(${frame.counter.pop * px})` });
      } else {
        set(counter, { opacity: 0 });
      }
      if (throwConfetti) {
        set(party, { transform: `translate(${view.x} ${view.y}) scale(${px})` });
        throwConfetti(time - script.breakAt);
      }
      team.coloca(view.x + runner.x * px, view.y + (runner.y - runner.hop) * px, runner.size * px, runner.side);
      team.pose(frame.running ? "corre" : frame.party ? "festeja" : "quieto", time * 10);
      return frame;
    };
  };

  // ---------- the panel ----------

  /** The line of progress: each one's colour up to where they are, and a mark per stamp. Returns paint(km). */
  const progress = (d, script, bar) => {
    const fill = h("span", { class: "resumen-ya" }, ...d.reparto.map((share) => {
      const color = d.grupo ? colour(d, share) : "var(--resumen-hecho)";
      return h("span", { style: `background:${color}` });
    }));
    const marks = script.stops.filter((stop) => stop.index && stop.sello).map((stop) => ({
      km: stop.km, node: h("i", { class: stop.goal ? "fin" : "", style: `left:${(stop.km / d.total) * 100}%` }),
    }));
    bar.classList.toggle("muchas", marks.length > 6);
    bar.append(fill, ...marks.map((mark) => mark.node));
    return (km) => {
      let from = 0;
      [...fill.children].forEach((node, i) => {
        const to = from + d.reparto[i].km;
        node.style.left = `${(from / d.total) * 100}%`;
        node.style.width = `${(Math.max(0, Math.min(to, km) - from) / d.total) * 100}%`;
        from = to;
      });
      marks.forEach((mark) => mark.node.classList.toggle("on", km >= mark.km - 1e-6));
    };
  };

  // ---------- the screen ----------

  /** Opens the summary of the answer `d` of /api/viaje/resumen (or a group's). `ops`: {volver (where the focus goes back), alCerrar(),
   *  saltar (the close button reads «Saltar»)}.
   *  False if one is already open. */
  function abrir(d, ops = {}) {
    if (open) return false;
    const opener = ops.volver || document.activeElement;
    const y = window.scrollY || 0;
    const geo = G.geography(d);
    const box = CORREDOR.caja(d.corredores.length, d.resto || 0, 1);
    const nose = CORREDOR.caja(d.corredores.length, 0, 1).x1 - 16;   // the chest of the leading one, from the middle of the pack
    const script = G.de(d, { line: geo.line, body: { x0: box.x0, x1: box.x1, nose } });
    const quiet = still();
    const fade = new Set();   // zooms that are only a fade on a slow phone; nothing is kept
    let zooming = null, frames = 0, spent = 0, postcard = false;
    let now = 0, playing = false, frame = 0, clock = 0, resume = false, closed = false;

    const button = (cls, text, label) => h("button", { type: "button", class: cls, ...(label ? { "aria-label": label } : {}) }, text);
    const close = ops.saltar ? button("resumen-cerrar resumen-saltar", T("sitio.resumen.saltar"))
      : button("resumen-cerrar", "✕", T("sitio.resumen.cerrar"));
    const svg = svgEl("svg", { viewBox: "0 0 400 519", role: "img",
      "aria-label": T("sitio.resumen.mapa", { origen: d.origen.nombre, meta: d.meta.nombre }) });
    const title = h("h2", {}), detail = h("p", { class: "resumen-detalle" });
    const num = h("p", { class: "resumen-num" }), sub = h("p", { class: "resumen-sub" });
    const bar = h("div", { class: "resumen-linea", "aria-hidden": "true" });
    const touch = button("resumen-toca", "", T("sitio.resumen.adelantar"));
    const pauseButton = button("resumen-pausa", T("sitio.resumen.pausar"));
    const range = h("input", { type: "range", min: "0", max: "1000", "aria-label": T("sitio.resumen.avance") });
    const again = button("resumen-repetir", T("sitio.resumen.repetir"));
    const photo = h("div", { class: "resumen-foto" }, svg);
    const view = h("div", { class: "resumen-vista" }, photo);
    const openCard = d.postal ? button("resumen-abrir", "", T("sitio.resumen.ver_postal")) : null;
    if (openCard) openCard.hidden = true;
    const stage = h("div", { class: "resumen-cine" },
      view,
      h("div", { class: "resumen-arriba" }, title, detail),
      h("div", { class: "resumen-abajo" }, num, sub, bar),
      touch, openCard);
    const controls = h("div", { class: "resumen-mandos" }, pauseButton, range, again);
    const layer = h("div", { class: "resumen-capa", role: "dialog", "aria-modal": "true", "aria-label": T("sitio.resumen.titulo") },
      h("div", { class: "resumen-barra" }, close), h("div", { class: "resumen-escenario" }, stage), controls);

    const paintMap = build(d, script, geo, svg);
    const paintBar = progress(d, script, bar);
    const paintCard = closing(d, script, view, photo);
    let detailKey = "";

    const show = () => {
      const painted = paintMap(now, fade);
      paintCard(now);
      if (openCard) openCard.hidden = !script.card || now < script.card.seal;
      const text = script.textAt(now);
      write(title, words(text.title));
      const people = text.detail === "people";
      const key = people ? "people" : words(text.detail);
      if (key !== detailKey) {
        detailKey = key;
        detail.classList.toggle("resumen-gente", people);
        if (people) detail.replaceChildren(...legend(d));
        else detail.textContent = key;
      }
      const big = words(text.num);
      write(num, big);
      num.classList.toggle("largo", big.length > 16);
      write(sub, words(text.sub));
      paintBar(script.kmAt(now));
      range.value = String(Math.round((now / script.duration) * 1000));
      write(pauseButton, T(playing ? "sitio.resumen.pausar" : now >= script.duration ? "sitio.resumen.ver" : "sitio.resumen.seguir"));
      return painted;
    };

    /** Times the first frames of each zoom: if they drag, the zooms still to come are only a fade. */
    const measure = (zoom, ms) => {
      if (zoom !== zooming) {
        zooming = zoom;
        frames = 0;
        spent = 0;
        return;
      }
      if (!zoom || frames >= SLOW_FRAMES) return;
      frames += 1;
      spent += ms;
      if (frames === SLOW_FRAMES && spent / frames > SLOW_MS) {
        script.zooms.filter((one) => one.from > now).forEach((one) => fade.add(one.id));
      }
    };

    // ---- the clock
    const halt = () => {
      if (frame) cancelAnimationFrame(frame);
      frame = 0;
    };
    const step = () => {
      frame = 0;
      if (closed || !playing) return;
      const time = performance.now();
      const ms = time - clock;
      now = Math.min(script.duration, now + Math.min(0.1, ms / 1000));
      clock = time;
      if (now >= script.duration) playing = false;
      measure(show().zoom, ms);
      if (playing) frame = requestAnimationFrame(step);
    };
    const play = (from) => {
      halt();
      if (from !== undefined) now = from;
      playing = !quiet && now < script.duration;
      resume = false;
      zooming = null;
      clock = performance.now();
      show();
      if (playing) frame = requestAnimationFrame(step);
    };
    const pause = () => {
      halt();
      playing = false;
      resume = false;
      show();
    };
    const toggle = () => (playing ? pause() : play(now >= script.duration ? 0 : now));
    const jump = () => {
      if (!quiet) play(script.skipFrom(now));
    };
    const visibility = () => {
      if (document.hidden && playing) {
        pause();
        resume = true;
      } else if (!document.hidden && resume) {
        play();
      }
    };

    // ---- leaving
    const finish = (ev) => {
      if (closed) return;
      closed = true;
      halt();
      window.removeEventListener("popstate", finish);
      window.removeEventListener("hashchange", finish);
      document.removeEventListener("keydown", keys, true);
      document.removeEventListener("visibilitychange", visibility);
      layer.remove();
      behind.forEach((el) => { el.inert = false; });
      document.body.classList.remove("resumen-abierto");
      open = null;
      window.scrollTo(0, y);
      if (opener && opener.isConnected !== false && opener.focus) opener.focus({ preventScroll: true });
      if (ops.alCerrar) ops.alCerrar();
      // only now, with the history entry of the summary gone, the postcard may push its own
      if (postcard && !(ev && ev.type === "hashchange")) abrirPostal(d.postal, { volver: opener });
    };
    const leave = () => {   // one history entry per opening: ✕ goes back through it, like the Android back button does
      if (history.state && history.state.resumen) history.back();
      else finish();
    };
    const toPostcard = () => {
      if (postcard) return;   // a double tap goes back only once
      postcard = true;
      halt();
      leave();
    };
    const keys = (ev) => {
      if (ev.key === "Escape") {
        ev.preventDefault();
        leave();
        return;
      }
      if (ev.key === "ArrowRight" && document.activeElement !== range) {
        ev.preventDefault();
        jump();
      }
      if (ev.key !== "Tab") return;   // the focus stays on the layer
      const picture = openCard && !openCard.hidden ? [close, touch, openCard] : [close, touch];
      const all = quiet ? picture : [...picture, pauseButton, range, again];
      const first = all[0], final = all[all.length - 1];
      if (ev.shiftKey && document.activeElement === first) {
        ev.preventDefault();
        final.focus();
      } else if (!ev.shiftKey && document.activeElement === final) {
        ev.preventDefault();
        first.focus();
      }
    };

    const behind = [...document.body.children].filter((el) => !el.inert);   // only what this layer makes inert is restored
    behind.forEach((el) => { el.inert = true; });
    document.body.classList.add("resumen-abierto");
    document.body.append(layer);
    open = layer;
    if (history.pushState) history.pushState({ resumen: true }, "");
    window.addEventListener("popstate", finish);
    window.addEventListener("hashchange", finish);
    document.addEventListener("keydown", keys, true);
    document.addEventListener("visibilitychange", visibility);
    close.addEventListener("click", leave);
    touch.addEventListener("click", jump);
    if (openCard) openCard.addEventListener("click", toPostcard);
    pauseButton.addEventListener("click", toggle);
    again.addEventListener("click", () => play(0));
    range.addEventListener("input", () => {
      const wanted = (Number(range.value) / 1000) * script.duration;   // read first: pausing writes the bar again
      pause();
      now = wanted;
      show();
    });
    close.focus({ preventScroll: true });
    if (quiet) {   // only the last picture, with everything on it; the controls keep their place
      controls.classList.add("resumen-quieto");
      play(script.duration);
    } else {
      play(0);
    }
    return true;
  }

  return { abrir, abierto: () => !!open };
})();
