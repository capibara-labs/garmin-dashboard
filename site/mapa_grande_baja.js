// Baja California on the big map (mapa_grande.js): the drawings of what grows and lives on the peninsula and where each thing is.
// A scene is only data: `drawings[name] = { box: [x0, y0, x1, y1] (what it takes, base at 0,0), art: svg text }`, `land[]` (plants by
// habitat: `area` = [west, south, east, north] in lon/lat, `n` of them, `size` = [least, most] times the drawing), and `living[]`
// (each with its place `at` = [lon, lat], its `domain` "sea" | "land", its `move` in CSS, how far it `reach`es [left, up, right, down]
// px, and `react` = the reaction of mapa_vida.js when tapped; the texts are `sitio.viaje.baja.<id>` and `<id>_x`).
// Flat drawings, colors are the --viaje-* tokens. The places themselves (a drawing per stage) come from viaje_dibujos.js.
(() => {
  if (typeof MAPA_GRANDE === "undefined" || typeof MAPA_VIDA === "undefined") return;
  const { r, p, c, linea, ellipse, group, puffs, splash } = MAPA_VIDA.kit();

  const palm = () => linea("M0 0Q3 -10 0 -20", "i8", 3)
    + linea("M0 -20Q-9 -27 -13 -17M0 -20Q9 -27 13 -17M0 -20Q-5 -32 -12 -28M0 -20Q5 -32 12 -28", "i7", 3);
  const wing = (inner) => `<g class="mg-flap">${inner}</g>`;

  const drawings = {
    // ── plants and stones (fixed) ──
    cirio: { box: [-9, -34, 9, 0], art: p("M-3 0L-1 -31H1L3 0Z", "i8")
      + linea("M-1 -26L-7 -29M1 -21L8 -25M-1 -15L-8 -18M1 -9L7 -12M0 -31L4 -34", "i7", 1.6)
      + c(-7, -29, 1.3, "i3") + c(8, -25, 1.3, "i3") + c(-8, -18, 1.3, "i3") + c(7, -12, 1.3, "i3") + c(4, -34, 2, "i3") },
    cardon: { box: [-12, -35, 12, 0], art: p("M-3.5 0V-30Q0 -36 3.5 -30V0Z", "mata2") + linea("M-3 -11Q-10 -11 -10 -22", "mata2", 3.4)
      + linea("M3 -15Q10 -15 10 -27", "mata2", 3.4) + linea("M0 -2V-30", "mata", 1) },
    agave: { box: [-12, -13, 12, 0], art: linea("M0 0L-11 -8M0 0L-6 -12M0 0L0 -13M0 0L6 -12M0 0L11 -8", "mata2", 3)
      + linea("M0 0L0 -9", "mata", 1.4) },
    palma: { box: [-14, -32, 14, 0], art: palm() },
    mata: { box: [-9, -10, 9, 0], art: c(-4, -3, 4, "mata") + c(3, -4, 4.5, "mata2") + c(0, -6, 3.5, "mata") },
    roca: { box: [-9, -7, 9, 0], art: p("M-9 0L-6 -6L2 -7L8 -3L9 0Z", "g0") + p("M-6 -6L2 -7L1 -2Z", "i6") },

    // ── the sea ──
    gray_whale: { box: [-34, -26, 38, 6], art: group("mv-p", p("M-30 1Q-30 -12 -10 -13Q10 -14 22 -5Q18 2 0 2Z", "g0")
      + p("M20 -4Q30 -9 28 -18Q33 -13 37 -15Q37 -5 24 1Z", "g0") + p("M-20 -1Q-4 3 14 -1Q-4 1 -20 -1Z", "i6") + c(-22, -7, 1.3, "g10")
      + c(-6, -10, 1.4, "i6") + c(4, -9, 1.2, "i6") + c(-14, -11, 1.1, "i6")
      + linea("M-12 -13Q-12 -22 -17 -25M-12 -13Q-10 -22 -6 -25", "i6", 1.6)) + linea("M-34 3q4 -3 8 0t8 0t8 0t8 0t8 0t8 0", "mar2", 2)
      + splash(-8, -14) },
    dolphin: { box: [-16, -17, 22, 4], art: group("mv-p", p("M-15 0Q-8 -14 6 -9Q13 -7 16 -11Q15 -4 8 0Q-2 3 -15 0Z", "g0")
      + p("M-2 -10L2 -17L4 -9Z", "g0")
      + p("M-12 0Q0 2 10 -2Q0 1 -12 0Z", "i6") + linea("M16 -10L21 -9", "g0", 2) + c(11, -9.5, 0.9, "g10")) + splash(0, -2) },
    sea_lion: { box: [-14, -17, 17, 4], art: group("mv-p", p("M-14 0Q-12 -8 -2 -9Q4 -17 10 -13Q14 -11 13 -7Q9 -5 8 -1Q0 3 -14 0Z", "i8")
      + linea("M-6 -3L-12 2", "i8", 2) + c(10, -11, 1, "i1") + c(14, -8.5, 1.3, "g10") + linea("M12 -7L18 -8M12 -6L18 -4", "i1", 0.8))
        + splash(2, -4) },
    pelican: { box: [-18, -13, 22, 6], art: group("mv-p", ellipse(0, 0, 8, 4, "i6")
      + wing(linea("M-1 -2Q-9 -11 -18 -7M1 -2Q9 -11 17 -7", "g0", 2.4))
      + c(9, -3, 3, "i6") + p("M11 -4L22 -1L11 0Z", "i3") + linea("M-8 1L-14 3", "g0", 2)) },
    gull: { box: [-9, -7, 9, 1], art: linea("M-8 0q4 -6 8 0q4 -6 8 0", "i6", 1.8) },
    fishing_boat: { box: [-18, -17, 19, 6], art: group("mv-p", p("M-16 -1H16L11 5H-11Z", "i4") + r(-8, -9, 9, 8, "i6")
      + p("M-9 -9L-3 -13L3 -9Z", "i8")
      + linea("M7 -1V-15M7 -15L15 -4", "i8", 1.4)) + linea("M-22 6q4 -3 8 0t8 0t8 0t8 0t8 0", "mar2", 2) },
    sailboat: { box: [-14, -27, 14, 6], art: group("mv-p", p("M-12 -1H12L8 5H-8Z", "i8") + linea("M0 -1V-24", "i8", 1.6)
      + p("M2 -23V-4H12Z", "i6")
      + p("M-2 -19V-4H-10Z", "i1")) + linea("M-18 6q4 -3 8 0t8 0t8 0t8 0", "mar2", 2) },
    whale_shark: { box: [-32, -10, 38, 9], art: group("mv-p", p("M-30 0Q-16 -8 10 -6Q28 -4 34 -1Q28 3 10 4Q-14 6 -30 0Z", "i5")
      + p("M-30 0L-37 -9L-31 -1L-36 7Z", "i5")
      + p("M-6 -6L-2 -12L4 -6Z", "i5") + c(-12, -2, 1.3, "i6") + c(-4, 0, 1.3, "i6") + c(4, -3, 1.3, "i6") + c(12, -1, 1.3, "i6")
      + c(-20, 1, 1.1, "i6") + c(20, -3, 1.2, "i6") + linea("M30 0H34", "g10", 1.2)) + splash(0, -4) },

    // ── the land ──
    roadrunner: { box: [-17, -23, 19, 2], art: group("mv-p", p("M-4 -10Q2 -16 8 -10Q6 -4 -4 -6Z", "i8") + linea("M-4 -9L-16 -12", "i8", 2.4)
      + linea("M8 -10L12 -15", "i8", 2.4) + c(12, -16, 2.6, "i8") + linea("M14 -16L19 -16", "i3", 1.4) + p("M10 -18L8 -23L13 -19Z", "i4")
      + linea("M0 -6L-2 0M3 -6L5 0", "i3", 1.4) + linea("M-2 -9L2 -9", "i6", 1)) + puffs(-8, 0, 3) },
    coyote: { box: [-20, -20, 20, 2], art: group("mv-p", ellipse(0, -9, 9, 5, "i2") + ellipse(0, -7, 7, 3, "i1")
      + linea("M-8 -9L-18 -6", "i2", 3.4)
      + linea("M7 -11L11 -16", "i2", 3) + c(12, -17, 3.2, "i2") + p("M10 -19L11 -24L14 -19Z", "i2") + linea("M14 -17L19 -16", "i2", 2)
      + c(19.5, -16, 1, "g10") + linea("M-5 -5V0M-2 -5V0M3 -5V0M6 -5V0", "i8", 1.8)) + puffs(12, -22, 3) },
    baja_car: { box: [-21, -19, 21, 4], art: group("mv-p", r(-18, -10, 34, 7, "i4") + p("M-8 -10L-5 -17H5L9 -10Z", "i4")
      + p("M-6 -10L-4 -15H3L6 -10Z", "i6")
      + linea("M-5 -18H5", "i8", 1.2) + c(-11, -2, 4.3, "g10") + c(10, -2, 4.3, "g10") + c(-11, -2, 1.6, "i6") + c(10, -2, 1.6, "i6")
      + r(-18, -8, 3, 3, "i3")) + puffs(-21, -2, 4) },
  };

  // plants by habitat, the scarce ones first so the many do not take their place (lon/lat boxes: the cirios around Cataviña,
  // the cardones of the desert, the palms of the oases...)
  const land = [
    { draw: "palma", area: [-112.4, 26.4, -111.5, 27.1], n: 8, size: [0.75, 0.95] },
    { draw: "palma", area: [-113.4, 27.0, -112.5, 27.6], n: 8, size: [0.75, 0.95] },
    { draw: "palma", area: [-110.6, 23.2, -110.0, 23.8], n: 6, size: [0.75, 0.95] },
    { draw: "palma", area: [-111.7, 25.7, -111.0, 26.3], n: 3, size: [0.75, 0.95] },
    { draw: "cirio", area: [-115.8, 28.8, -113.8, 30.4], n: 36, size: [0.8, 1.15] },
    { draw: "roca", area: [-115.2, 29.3, -114.2, 30.2], n: 16, size: [0.8, 1.3] },
    { draw: "cardon", area: [-115.4, 27.0, -111.8, 29.6], n: 28, size: [0.8, 1.1] },
    { draw: "cardon", area: [-112.6, 23.5, -109.7, 26.2], n: 34, size: [0.8, 1.1] },
    { draw: "agave", area: [-117.1, 30.4, -115.6, 32.5], n: 20, size: [0.8, 1.1] },
    { draw: "agave", area: [-111.2, 22.9, -109.6, 24.2], n: 12, size: [0.8, 1.1] },
    { draw: "mata", area: [-117.1, 30.4, -115.4, 32.5], n: 30, size: [0.8, 1.2] },
    { draw: "mata", area: [-114.6, 25.5, -111.0, 28.6], n: 26, size: [0.8, 1.2] },
  ];

  // what lives, each where it lives (see the facts in viaje/orden/baja_california.yaml)
  const sea = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "sea", move, reach, ...extra });
  const dry = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "land", move, reach, ...extra });
  const living = [
    sea("gray_whale", "gray_whale", -115.0, 27.75, "bob", [5, 5, 5, 5], { tied: true, react: "dive", duration: 7 }),   // of Guerrero Negro
    sea("gray_whale", "gray_whale", -113.8, 26.75, "bob", [5, 5, 5, 5], { tied: true, react: "dive", duration: 8 }),   // and of San Ignacio
    sea("dolphins", "dolphin", -117.3, 31.2, "leap", [4, 18, 24, 4], { react: "jump", duration: 5 }),
    sea("dolphins", "dolphin", -111.0, 25.9, "leap", [4, 18, 24, 4], { react: "jump", duration: 6 }),
    sea("dolphins", "dolphin", -116.3, 29.4, "leap", [4, 18, 24, 4], { react: "jump", duration: 5.5, far: false }),
    sea("sea_lion", "sea_lion", -110.3, 24.8, "bob", [4, 4, 4, 4], { tied: true, react: "swim", duration: 4 }),   // Los Islotes, off La Paz
    sea("sea_lion", "sea_lion", -109.75, 22.8, "bob", [4, 4, 4, 4], { tied: true, react: "swim", duration: 4.5 }),   // the rocks of Cabo
    sea("whale_shark", "whale_shark", -110.0, 24.45, "drift", [26, 4, 26, 4], { tied: true, react: "swim", duration: 16 }),   // La Paz
    sea("pelican", "pelican", -112.2, 27.0, "fly", [90, 10, 90, 10], { react: "fly", duration: 22 }),
    sea("pelican", "pelican", -116.9, 29.9, "fly", [70, 10, 70, 10], { react: "fly", duration: 20 }),
    sea("pelican", "pelican", -110.7, 24.4, "fly", [70, 10, 70, 10], { react: "fly", duration: 18, far: false }),
    sea("fishing_boat", "fishing_boat", -116.5, 30.55, "drift", [30, 3, 30, 3], { react: "walk", duration: 14 }),   // San Quintín
    sea("fishing_boat", "fishing_boat", -117.2, 31.7, "drift", [26, 3, 26, 3], { duration: 13, far: false }),
    sea("fishing_boat", "fishing_boat", -110.9, 25.7, "drift", [26, 3, 26, 3], { duration: 15, far: false }),
    sea("sailboat", "sailboat", -110.2, 24.3, "drift", [24, 3, 24, 3], { react: "walk", duration: 17 }),   // La Paz
    sea("sailboat", "sailboat", -109.55, 23.15, "drift", [24, 3, 24, 3], { duration: 18, far: false }),
    sea("gull", "gull", -117.1, 31.3, "fly", [50, 8, 50, 8], { duration: 12, far: false }),
    sea("gull", "gull", -112.2, 26.2, "fly", [70, 8, 70, 8], { duration: 13, far: false }),
    sea("gull", "gull", -115.6, 28.5, "fly", [70, 8, 70, 8], { duration: 11, far: false }),
    sea("gull", "gull", -110.4, 23.1, "fly", [70, 8, 70, 8], { duration: 14, far: false }),
    dry("roadrunner", "roadrunner", -115.0, 30.0, "run", [36, 2, 36, 2], { react: "gallop", duration: 7 }),
    dry("roadrunner", "roadrunner", -112.7, 27.6, "run", [36, 2, 36, 2], { react: "gallop", duration: 8, far: false }),
    dry("coyote", "coyote", -113.7, 27.45, "bob", [3, 3, 3, 3], { react: "howl", duration: 3 }),
    dry("coyote", "coyote", -116.3, 31.0, "bob", [3, 3, 3, 3], { react: "howl", duration: 3.5, far: false }),
    dry("baja_car", "baja_car", -115.45, 30.35, "drive", [44, 2, 44, 2], { react: "horn", duration: 11 }),
  ];

  MAPA_GRANDE.registrar("baja_california", { texts: "baja", drawings, land, living });
})();
