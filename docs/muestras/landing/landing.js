// Landing sample: mounts the site's real components (DS, VIAJE_MAPA, CORREDOR, VESTUARIO, BAILES, VIAJE_PASAPORTE) with fake data.
// Nothing here talks to a server. Animations start when their area scrolls into view and stop when it leaves;
// with prefers-reduced-motion everything stays on a still frame.
(() => {
  const REDUCIDO = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (id) => document.getElementById(id);
  const { mapaSVG, cuerpoDe, ponerCorredor } = VIAJE_MAPA;
  const { selloSVG, giroDe } = VIAJE_PASAPORTE;
  const CICLO = 8200;   // ms between runs of the map animation (runs ~3.4 s, the rest it stays at the stop)

  /** Runs one section; a failure in one never blocks the others. */
  const seccion = (nombre, fn) => { try { fn(); } catch (e) { console.error(`landing ${nombre}:`, e && e.stack || e); } };
  /** `alEntrar` when `el` is at least a third visible, `alSalir` when it leaves. Without IntersectionObserver: starts once. */
  function alVerse(el, alEntrar, alSalir) {
    if (REDUCIDO) return;
    if (typeof IntersectionObserver === "undefined") { alEntrar(); return; }
    new IntersectionObserver((v) => { const e = v[v.length - 1]; if (e.isIntersecting) alEntrar(); else alSalir(); }, { threshold: 0.35 }).observe(el);
  }

  // ── theme button (same as /diseno) ──
  function tema() {
    const caja = $("ld-tema");
    const pinta = () => {
      const claro = document.documentElement.getAttribute("data-theme") === "light";
      caja.replaceChildren(DS.botonIco(claro ? "luna" : "sol", `Cambiar a tema ${claro ? "oscuro" : "claro"}`, { onclick: () => {
        const t = claro ? "dark" : "light";
        document.documentElement.setAttribute("data-theme", t);
        document.querySelector('meta[name="color-scheme"]').setAttribute("content", t);
        try { localStorage.setItem("tema", t); } catch (e) { /* no storage: only this visit */ }
        pinta();
      } }));
    };
    pinta();
  }

  // ── a trip map with its runners: the same calls viaje.js makes (mapaSVG + ponerCorredor), without its screen around ──
  /** Paints route `x` of response `d` with `van` = {lista: [{viste, color, yo}], resto, k}. The still frame is the final one; `mapa.repetir(0)` runs it. */
  function pintarMapa(mapa, d, x, van) {
    const v = x.vista;
    const geo = { cuerpo: cuerpoDe(van.lista.length, van.resto || 0, van.k), z: 1, lejos: false, nombres: v.nombres, sin: null, franja: 0, reg: false, datos: v.datos };
    mapa.innerHTML = mapaSVG({ d, rs: [x], ruta: x, km: v.km, todo: false, alt: v.mapa_alt, tramos: null, geo });
    ponerCorredor(mapa, { ...van, u: 1, sigue: geo.sigue, vb: geo.vb, C: geo.C, muestras: geo.muestras, rep: geo.rep, cam: geo.cam, cuerpo: geo.cuerpo, mio: null,
      ruta: x, km: v.km, tramos: null, paso: "sitio.viaje.paso", llave: null });
  }
  /** Loops the run while the map is in view. `espera`: ms before the first run (so two maps never move in step). */
  function correrMientrasSeVe(mapa, espera = 0) {
    let t1 = 0, t2 = 0;
    const corre = () => { if (mapa.repetir) mapa.repetir(0); };
    alVerse(mapa, () => { if (t1 || t2) return; t1 = setTimeout(() => { corre(); t2 = setInterval(corre, CICLO); }, espera); },
      () => { clearTimeout(t1); clearInterval(t2); t1 = t2 = 0; if (mapa.parar) mapa.parar(); });
  }

  // ── 2. Tus viajes ──
  const VESTE_YUC = ["playera_amarilla", "jade", "huaraches", "jipi"];
  function viajes() {
    const d = VIAJE_YUCATAN, x = d.rutas.find((r) => r.id === "chichen");
    const mapa = $("ld-mapa");
    pintarMapa(mapa, d, x, { lista: [{ viste: VESTE_YUC, reloj: true, yo: true }], resto: 0, k: 0.95 });
    $("ld-ruta-t").textContent = `Mérida → ${x.nombre}`;
    $("ld-ruta-km").textContent = x.vista.resumen;
    correrMientrasSeVe(mapa);

    // passport: four stamps that land one after the other (CSS animation, restarted each cycle)
    const sellos = $("ld-sellos");
    const cuatro = [
      { id: "yucatan/progreso/p", nombre: "Progreso", dibujo: "faro", hecho: true, fecha: "28 nov 2026" },
      { id: "yucatan/izamal/p", nombre: "Izamal", dibujo: "convento", hecho: true, fecha: "12 dic 2026" },
      { id: "yucatan/chichen/p", nombre: "Chichén Itzá", dibujo: "piramide", hecho: true, fecha: "20 dic 2026" },
      { id: "yucatan/campeche/p", nombre: "Campeche", dibujo: "baluarte", hecho: false },
    ];
    cuatro.forEach((q, i) => {
      const s = document.createElement("span");
      s.className = "ld-sello";
      s.style.setProperty("--i", String(i));
      s.innerHTML = selloSVG({ grupo: false, dorado: false, numero: null, ...q }, giroDe(q.id));
      sellos.append(s);
    });
    let ts = 0;
    alVerse(sellos, () => {
      if (ts) return;
      const vuelta = () => { sellos.classList.remove("on"); void sellos.offsetWidth; sellos.classList.add("on"); };
      vuelta();
      ts = setInterval(vuelta, CICLO);
    }, () => { clearInterval(ts); ts = 0; });

    // the dance (bailes.js) on the real monito, with the zone's outfit
    const svg = $("ld-baile");
    const fig = CORREDOR.figura(svg, { viste: VESTE_YUC, reloj: true });
    fig.coloca(0, 0, 1, 1);
    fig.pose("quieto");
    let tb = 0, cancela = null, activo = false;
    const baila = () => {
      if (!activo) return;
      cancela = BAILES.animar(fig, svg, "yucatan", 2, { base: { x: 0, y: 0, k: 1 }, alTerminar: () => { cancela = null; if (activo) tb = setTimeout(baila, 1600); } });
    };
    alVerse(svg, () => { if (activo) return; activo = true; baila(); },
      () => { activo = false; clearTimeout(tb); if (cancela) { cancela(); cancela = null; } });

    // outfit pieces earned along the route
    const piezas = $("ld-piezas");
    [["jipi", "Jipi"], ["guayabera", "Guayabera"], ["huaraches", "Huaraches"], ["jade", "Collar de jade"]].forEach(([id, nombre]) => {
      const p = document.createElement("div");
      p.className = "ld-pieza";
      p.innerHTML = CORREDOR.pieza(id);
      const t = document.createElement("span");
      t.textContent = nombre;
      p.append(t);
      piezas.append(p);
    });
  }

  // ── 3. Tu plan ──
  function plan() {
    const sn = (nombre) => h("span", { class: "sn" }, DS.ico("correr"), h("span", {}, nombre));
    const cal = DS.calendario(
      DS.diaCal({ nombre: "lun", numero: 14, titulo: "lunes 14: descanso" }),
      DS.diaCal({ nombre: "mar", numero: 15, numeroEnMarca: true, titulo: "martes 15: corrida de 25 min", hijos: [h("span", { class: "circ" }, "25"), sn("Z2 #1")] }),
      DS.diaCal({ nombre: "mié", numero: 16, titulo: "miércoles 16: descanso" }),
      DS.diaCal({ nombre: "jue", numero: 17, hoy: true, titulo: "jueves 17: hoy, 30 min", hijos: [sn("30′")] }),
      DS.diaCal({ nombre: "vie", numero: 18, titulo: "viernes 18: descanso" }),
      DS.diaCal({ nombre: "sáb", numero: 19, titulo: "sábado 19: 40 min", hijos: [sn("40′")] }),
      DS.diaCal({ nombre: "dom", numero: 20, titulo: "domingo 20: descanso" }));
    const sil = (min) => DS.silueta([[min, "Z2"]], { alto: 30, conTip: false });
    const filas = DS.tarjeta({ clase: "filas" },
      DS.filaSesion({ nombre: "Trote suave", minutos: 25, estado: { clase: "ok", simbolo: "✓", texto: "Hecha" }, silueta: sil(25) }),
      DS.filaSesion({ nombre: "Trote y caminata", minutos: 30, hoy: true, abierta: true, estado: { clase: "nd", simbolo: "—", texto: "Pendiente" }, silueta: sil(30),
        cuerpo: [DS.barraTroteCaminata({ trote: 20, caminata: 10, nota: "Trotas 4 minutos, caminas 1 minuto, y así 6 veces." }),
          h("p", { class: "nota" }, "Arranca suave. Si te falta el aire, camina: así también avanzas.")] }),
      DS.filaSesion({ nombre: "Larga", minutos: 40, estado: { clase: "nd", simbolo: "—", texto: "Pendiente" }, silueta: sil(40) }));
    $("ld-plan").append(DS.tarjeta({ titulo: "Tu semana" }, cal), filas,
      h("p", { class: "nota" }, "¿Una semana difícil? Repítela y tu plan se acomoda, sin perder la carrera que tienes en el calendario."));
  }

  // ── 4. Tu cuerpo ──
  function cuerpo() {
    const lunes = (i) => { const f = new Date(2026, 8, 7); f.setDate(f.getDate() + 7 * i); return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`; };
    const SERIES = {
      peso: { nombre: "Peso", unidad: "kg", y: [82.4, 82.1, 81.8, 81.9, 81.2, 80.9, 80.7, 80.3, 80.4, 80.0, 79.8, 79.6] },
      musculo: { nombre: "Músculo", unidad: "kg", y: [34.1, 34.2, 34.2, 34.4, 34.5, 34.6, 34.8, 34.9, 35.0, 35.1, 35.2, 35.3] },
      grasa: { nombre: "Grasa", unidad: "%", y: [24.6, 24.4, 24.1, 24.0, 23.5, 23.2, 22.9, 22.7, 22.4, 22.2, 21.9, 21.7] },
    };
    const zona = h("div", { class: "ld-cuerpo-graf" });
    const dibuja = (id) => {
      const s = SERIES[id];
      zona.replaceChildren(DS.graficaLinea({ alto: 170, etiqueta: `${s.nombre} por semana`, etiquetaFinal: `${fmt(s.y[s.y.length - 1], 1)} ${s.unidad}`,
        serie: s.y.map((y, i) => ({ fecha: lunes(i), y })), fmtY: (v) => fmt(v, 1),
        texto: (p) => `Semana del ${fmt(parseFecha(p.fecha).getDate(), 0)} ${MESES[parseFecha(p.fecha).getMonth()]}\n${s.nombre} ${fmt(p.y, 1)} ${s.unidad}` }));
    };
    const seg = DS.segmento({ etiqueta: "Qué medida ver", activo: "peso", opciones: Object.entries(SERIES).map(([id, s]) => ({ id, texto: s.nombre })), onCambio: dibuja });
    dibuja("peso");
    const foto = h("div", { class: "ld-foto" }, h("span", { class: "ld-foto-ico" }, DS.ico("foto")),
      h("p", {}, h("b", {}, "Una foto de tu báscula"), " y la leemos por ti: peso, músculo y grasa, sin teclear nada."));
    $("ld-cuerpo").append(DS.tarjeta({ titulo: "Tu cuerpo, semana a semana" }, foto, seg, zona));
  }

  // ── 5. Grupos y chat ──
  function grupos() {
    const d = VIAJE_HOLANDA, x = d.rutas.find((r) => r.id === "amsterdam");
    const mapa = $("ld-mapa-g");
    const lista = [
      { viste: ["lentes_redondos", "bufanda_delft", "zuecos"], color: "var(--viaje-g1)", reloj: true, yo: true },
      { viste: ["corona_tulipanes", "playera_rayas"], color: "var(--viaje-g4)" },
      { viste: ["mochila_cubo", "playera_naranja"], color: "var(--viaje-g6)" },
    ];
    pintarMapa(mapa, d, x, { lista, resto: 0, k: 0.8 });
    $("ld-g-t").textContent = "Los Fieras · Holanda";
    $("ld-g-km").textContent = x.vista.resumen;
    correrMientrasSeVe(mapa, 2600);

    const chat = $("ld-chat");
    chat.append(
      DS.tarjeta({}, h("div", { class: "ld-caras" }, DS.avatar({ iniciales: "A", color: 1 }), DS.avatar({ iniciales: "L", color: 3 }), DS.avatar({ iniciales: "Tú", color: 0 }), h("span", { style: "margin-left: var(--space-12)" }, "Ana, Luis y tú")),
        h("div", { class: "cb-lista" },
          DS.chatDia("Hoy"),
          DS.burbujaChat({ nombre: "Ana", iniciales: "A", color: 1, texto: "¡Llegamos a Ámsterdam esta semana!", hora: "6:41 p. m.", reacciones: [{ emoji: "🔥", n: 2, mia: true }, { emoji: "👏", n: 1, mia: false }] }),
          DS.burbujaChat({ nombre: "Luis", iniciales: "L", color: 3, texto: "Yo salgo mañana a las 6, ¿quién se apunta?", hora: "6:43 p. m." }),
          DS.burbujaChat({ yo: true, texto: "¡Va! Ahí nos vemos.", hora: "6:44 p. m." }),
          DS.chatAuto({ texto: "Luis corrió 5.2 km" }))));
  }

  seccion("tema", tema);
  seccion("viajes", viajes);
  seccion("plan", plan);
  seccion("cuerpo", cuerpo);
  seccion("grupos", grupos);
})();
