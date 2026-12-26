// What the scenes of the big map (mapa_grande_<trip>.js) share: sea animals, boats, birds, plants and stones that live in more than one
// trip. A scene takes them with `...MAPA_GRANDE.comun` in its `drawings`. Each one is `{ box: [x0, y0, x1, y1] (what it takes, base at
// 0,0), art: svg text }`; the colors are the --viaje-* tokens and the classes `mv-p` / `mg-flap` are what moves when it is tapped / flies.
(() => {
  if (typeof MAPA_GRANDE === "undefined" || typeof MAPA_VIDA === "undefined") return;
  const { r, p, c, linea, ellipse, group, splash } = MAPA_VIDA.kit();
  const wing = (inner) => `<g class="mg-flap">${inner}</g>`;
  const waves = (x, y) => linea(`M${x} ${y}q4 -3 8 0t8 0t8 0t8 0t8 0`, "mar2", 2);

  MAPA_GRANDE.comun = {
    gull: { box: [-9, -7, 9, 1], art: linea("M-8 0q4 -6 8 0q4 -6 8 0", "i6", 1.8) },
    pelican: { box: [-18, -13, 22, 6], art: group("mv-p", ellipse(0, 0, 8, 4, "i6")
      + wing(linea("M-1 -2Q-9 -11 -18 -7M1 -2Q9 -11 17 -7", "g0", 2.4))
      + c(9, -3, 3, "i6") + p("M11 -4L22 -1L11 0Z", "i3") + linea("M-8 1L-14 3", "g0", 2)) },
    stork: { box: [-17, -13, 18, 4], art: group("mv-p", ellipse(0, -1, 6, 3, "i6")
      + wing(linea("M-1 -2Q-8 -10 -16 -6M1 -2Q8 -10 15 -6", "i6", 3) + linea("M-12 -8L-16 -6M11 -8L15 -6", "g10", 2.2))
      + linea("M6 -2L16 -3", "i4", 1.8) + linea("M-5 1L-14 3", "i4", 1.4)) },
    dolphin: { box: [-16, -17, 22, 4], art: group("mv-p", p("M-15 0Q-8 -14 6 -9Q13 -7 16 -11Q15 -4 8 0Q-2 3 -15 0Z", "g0")
      + p("M-2 -10L2 -17L4 -9Z", "g0") + p("M-12 0Q0 2 10 -2Q0 1 -12 0Z", "i6") + linea("M16 -10L21 -9", "g0", 2)
      + c(11, -9.5, 0.9, "g10")) + splash(0, -2) },
    fishing_boat: { box: [-18, -17, 19, 6], art: group("mv-p", p("M-16 -1H16L11 5H-11Z", "i4") + r(-8, -9, 9, 8, "i6")
      + p("M-9 -9L-3 -13L3 -9Z", "i8") + linea("M7 -1V-15M7 -15L15 -4", "i8", 1.4)) + waves(-22, 6) },
    sailboat: { box: [-14, -27, 14, 6], art: group("mv-p", p("M-12 -1H12L8 5H-8Z", "i8") + linea("M0 -1V-24", "i8", 1.6)
      + p("M2 -23V-4H12Z", "i6") + p("M-2 -19V-4H-10Z", "i1")) + waves(-18, 6) },
    whale_shark: { box: [-32, -10, 38, 9], art: group("mv-p", p("M-30 0Q-16 -8 10 -6Q28 -4 34 -1Q28 3 10 4Q-14 6 -30 0Z", "i5")
      + p("M-30 0L-37 -9L-31 -1L-36 7Z", "i5") + p("M-6 -6L-2 -12L4 -6Z", "i5") + c(-12, -2, 1.3, "i6") + c(-4, 0, 1.3, "i6")
      + c(4, -3, 1.3, "i6") + c(12, -1, 1.3, "i6") + c(-20, 1, 1.1, "i6") + c(20, -3, 1.2, "i6") + linea("M30 0H34", "g10", 1.2))
      + splash(0, -4) },
    palma: { box: [-14, -32, 14, 0], art: linea("M0 0Q3 -10 0 -20", "i8", 3)
      + linea("M0 -20Q-9 -27 -13 -17M0 -20Q9 -27 13 -17M0 -20Q-5 -32 -12 -28M0 -20Q5 -32 12 -28", "i7", 3)
      + c(-2, -19, 1.8, "i8") + c(2, -19, 1.8, "i8") },
    mata: { box: [-9, -10, 9, 0], art: c(-4, -3, 4, "mata") + c(3, -4, 4.5, "mata2") + c(0, -6, 3.5, "mata") },
    roca: { box: [-9, -7, 9, 0], art: p("M-9 0L-6 -6L2 -7L8 -3L9 0Z", "g0") + p("M-6 -6L2 -7L1 -2Z", "i6") },
    sheep: { box: [-11, -15, 13, 0], art: group("mv-p", linea("M-4 -3V0M4 -3V0", "g10", 1.8) + ellipse(0, -6, 8, 5.5, "i6")
      + c(-4, -9, 3.4, "i6") + c(2, -10, 3.6, "i6") + ellipse(8, -8, 3.2, 3.8, "g10") + c(9, -9, 0.7, "i6")) },
    hill: { box: [-24, -17, 26, 0], art: p("M-24 0Q-12 -17 0 -14Q14 -17 26 0Z", "colina") + p("M-8 -9Q0 -14 8 -9Q0 -11 -8 -9Z", "mata2") },
  };
})();
