// /empezar: the three drawings, made with the site's real components and the landing page's sample data
// (/estaticos/landing_demo_<lang>.json). Nothing personal is asked from the server. An animation runs only while its slide is in view;
// with prefers-reduced-motion every drawing is a still frame.
(async () => {
  "use strict";
  const REDUCED_MOTION = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const CYCLE_MS = 8200;   // between runs of a map (it runs for ~3.4 s and rests at the stop the rest of the time)
  const YUCATAN_OUTFIT = ["playera_amarilla", "jade", "huaraches", "jipi"];

  /** Draws one slide; a failure in one never blocks the others. */
  function draw(number, paint, demo) {
    const box = document.getElementById(`emp-arte-${number}`);
    if (!box) return;
    try {
      paint(box, demo);
    } catch (error) {
      console.error(`empezar art ${number}:`, (error && error.stack) || error);
    }
  }

  /** `onEnter` when at least a third of `element` is visible, `onLeave` when it is not. Never with reduced motion. */
  function whileInView(element, onEnter, onLeave) {
    if (REDUCED_MOTION) return;
    if (typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver((entries) => {
      if (entries[entries.length - 1].isIntersecting) onEnter();
      else onLeave();
    }, { threshold: 0.35 });
    observer.observe(element);
  }

  /** A route map with its runners (the same calls as the landing page). The still frame is the end of the run. */
  function paintMap(box, response, route, runners) {
    const { mapaSVG, cuerpoDe, ponerCorredor } = VIAJE_MAPA;
    const map = document.createElement("div");
    map.className = "v-mapa";
    box.append(map);
    const view = route.vista;
    const geo = {
      cuerpo: cuerpoDe(runners.lista.length, runners.resto, runners.k),
      z: 1,
      lejos: false,
      nombres: view.nombres,
      sin: null,
      franja: 0,
      reg: false,
      datos: view.datos,
    };
    map.innerHTML = mapaSVG({ d: response, rs: [route], ruta: route, km: view.km, todo: false, alt: view.mapa_alt, tramos: null, geo });
    ponerCorredor(map, {
      ...runners,
      u: 1,
      sigue: geo.sigue,
      vb: geo.vb,
      C: geo.C,
      muestras: geo.muestras,
      rep: geo.rep,
      cam: geo.cam,
      cuerpo: geo.cuerpo,
      mio: null,
      ruta: route,
      km: view.km,
      tramos: null,
      paso: "sitio.viaje.paso",
      llave: null,
    });
    let timer = 0;
    const run = () => {
      if (map.repetir) map.repetir(0);
    };
    whileInView(box, () => {
      if (timer) return;
      run();
      timer = setInterval(run, CYCLE_MS);
    }, () => {
      clearInterval(timer);
      timer = 0;
      if (map.parar) map.parar();
    });
  }

  function paintTrip(box, demo) {
    const response = demo.yucatan;
    const route = response.rutas.find((candidate) => candidate.id === "chichen");
    const runner = { viste: YUCATAN_OUTFIT, reloj: true, yo: true };
    paintMap(box, response, route, { lista: [runner], resto: 0, k: 0.95 });
  }

  function paintFriends(box, demo) {
    const response = demo.holanda;
    const route = response.rutas.find((candidate) => candidate.id === "amsterdam");
    const runners = [
      { viste: ["lentes_redondos", "bufanda_delft", "zuecos"], color: "var(--viaje-g1)", reloj: true, yo: true },
      { viste: ["corona_tulipanes", "playera_rayas"], color: "var(--viaje-g4)" },
      { viste: ["mochila_cubo", "playera_naranja"], color: "var(--viaje-g6)" },
    ];
    paintMap(box, response, route, { lista: runners, resto: 0, k: 0.8 });
  }

  /** The Monito with its watch on, dancing like on the landing page. */
  function paintWatch(box) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "emp-mono");
    svg.setAttribute("viewBox", "-50 -90 100 96");
    svg.setAttribute("aria-hidden", "true");
    box.append(svg);
    const figure = CORREDOR.figura(svg, { viste: YUCATAN_OUTFIT, reloj: true });
    figure.coloca(0, 0, 1, 1);
    figure.pose("quieto");
    let timer = 0;
    let cancel = null;
    let active = false;
    const dance = () => {
      if (!active) return;
      const onEnd = () => {
        cancel = null;
        if (active) timer = setTimeout(dance, 1600);
      };
      cancel = BAILES.animar(figure, svg, "yucatan", 2, { base: { x: 0, y: 0, k: 1 }, alTerminar: onEnd });
    };
    whileInView(box, () => {
      if (active) return;
      active = true;
      dance();
    }, () => {
      active = false;
      clearTimeout(timer);
      if (cancel) cancel();
      cancel = null;
    });
  }

  const language = document.documentElement.lang === "en" ? "en" : "es";
  try {
    if (!(await cargarIdioma(language))) return;
  } catch (error) {
    return;   // offline: the slides keep their texts, without drawings
  }
  draw(3, paintWatch);
  let demo = null;
  try {
    const response = await fetch(`/estaticos/landing_demo_${language}.json`);
    if (response.ok) demo = await response.json();
  } catch (error) {
    return;   // offline: no maps
  }
  if (!demo) return;
  draw(1, paintTrip, demo);
  draw(2, paintFriends, demo);
})();
