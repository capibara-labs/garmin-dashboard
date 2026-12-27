// The Netherlands on the big map (mapa_grande.js; the format of a scene is in mapa_grande_baja.js): what grows and lives there and where,
// each thing in its habitat. The animals and things of the classic map of Holland (viaje/holanda.yaml `vida`, art in mapa_vida_holanda.js)
// are taken as they are; the texts are `sitio.viaje.holanda.<id>` and `<id>_x`. Facts of the new ones:
//   the seals of the Wadden Sea https://en.wikipedia.org/wiki/Wadden_Sea (a World Heritage Site), the Texel sheep
//   https://en.wikipedia.org/wiki/Texel_sheep (a breed from the island), the stork nests on roofs and towers.
// The islands, the IJsselmeer and the Markermeer are drawn by hand (lon/lat outlines); the coast polygon of the trip has no water inland.
(() => {
  if (typeof MAPA_GRANDE === "undefined" || typeof MAPA_VIDA === "undefined" || !MAPA_GRANDE.comun) return;
  const { p, c, linea, ellipse, group } = MAPA_VIDA.kit();

  const drawings = {
    ...MAPA_GRANDE.comun,
    windmill: { box: [-19, -41, 19, 0], art: DIBUJOS.dib("molino") },
    poplar: { box: [-6, -34, 6, 0], art: linea("M0 0V-6", "i8", 2.4) + p("M0 -34Q-8 -22 -5 -7H5Q8 -22 0 -34Z", "mata2")
      + p("M0 -34Q4 -22 3 -9H0Z", "mata") },
    seal: { box: [-18, -11, 15, 2], art: group("mv-p", ellipse(0, -4, 12, 4.6, "g0") + c(11, -6, 3.6, "g0") + c(12.6, -7, 0.8, "g10")
      + p("M-11 -3L-18 -1L-11 -1Z", "g0") + linea("M2 -1L5 2", "g0", 2) + linea("M14 -5L18 -4M14 -4L18 -2", "g10", 0.7)) },
    hill_tree: { box: [-9, -16, 9, 0], art: linea("M0 0V-6", "i8", 2.4) + c(0, -11, 6.5, "mata2") + c(-3, -8, 4, "mata") },
  };

  const islands = [
    [[4.66, 52.99], [4.86, 52.98], [4.99, 53.08], [4.96, 53.2], [4.78, 53.21], [4.67, 53.1]],   // Texel
    [[5.02, 53.26], [5.2, 53.3], [5.24, 53.27], [5.06, 53.23]],   // Vlieland
  ];
  const lakes = [
    [[5.07, 52.93], [5.35, 53.06], [5.52, 52.98], [5.4, 52.86], [5.68, 52.82], [5.68, 52.68], [5.58, 52.6], [5.3, 52.64], [5.05, 52.66],
      [5.04, 52.8]],   // IJsselmeer
    [[5.12, 52.6], [5.3, 52.6], [5.35, 52.45], [5.2, 52.36], [5.1, 52.46]],   // Markermeer
  ];

  const land = [
    { draw: "tulips", area: [4.45, 52.15, 4.65, 52.35], n: 6, size: [0.9, 1.1] },
    { draw: "tulips", area: [5.72, 52.55, 6.0, 52.8], n: 5, size: [0.9, 1.1] },
    { draw: "windmill", area: [4.52, 51.84, 4.74, 51.95], n: 2, size: [0.5, 0.6] },
    { draw: "windmill", area: [4.7, 52.4, 4.92, 52.55], n: 2, size: [0.5, 0.6] },
    { draw: "windmill", area: [4.6, 52.6, 5.0, 52.9], n: 2, size: [0.5, 0.6] },
    { draw: "greenhouse", area: [4.1, 51.92, 4.3, 52.05], n: 2, size: [0.8, 1] },
    { draw: "sheep", area: [4.7, 53.0, 4.95, 53.19], n: 7, size: [0.9, 1.1] },
    { draw: "sheep", area: [5.4, 53.0, 6.0, 53.25], n: 7, size: [0.9, 1.1] },
    { draw: "cow", area: [4.5, 52.4, 5.0, 52.9], n: 6, size: [0.8, 1] },
    { draw: "cow", area: [5.5, 52.9, 6.2, 53.2], n: 6, size: [0.8, 1] },
    { draw: "cow", area: [5.4, 52.3, 6.3, 52.7], n: 5, size: [0.8, 1] },
    { draw: "cow", area: [4.8, 51.4, 5.8, 51.9], n: 5, size: [0.8, 1] },
    { draw: "poplar", area: [4.6, 51.3, 6.5, 52.9], n: 28, size: [0.8, 1] },
    { draw: "hill", area: [5.6, 50.7, 6.1, 50.95], n: 4, size: [0.8, 1] },
    { draw: "hill_tree", area: [5.6, 50.7, 6.1, 50.95], n: 8, size: [0.8, 1] },
    { draw: "mata", area: [5.0, 51.3, 6.5, 52.3], n: 24, size: [0.8, 1.2] },
    { draw: "mata", area: [6.2, 52.3, 7.0, 53.3], n: 12, size: [0.8, 1.2] },
  ];

  const sea = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "sea", move, reach, ...extra });
  const dry = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "land", move, reach, ...extra });
  const living = [
    // the things of the classic map, each one where it belongs
    dry("dike_boy", "dike_boy", 4.69, 52.26, "still", [0, 0, 0, 0], { tied: true, react: "water_gush" }),
    dry("kabouter", "kabouter", 5.96, 52.12, "bob", [2, 2, 2, 2], { react: "poof", duration: 3 }),
    dry("cow", "cow", 4.81, 52.45, "bob", [2, 2, 2, 2], { react: "jump", duration: 5 }),
    dry("tulips", "tulips", 5.88, 52.68, "still", [0, 0, 0, 0], { tied: true, react: "bloom" }),
    dry("bike", "bike", 4.69, 52.1, "run", [30, 1, 30, 1], { react: "bike_ride", duration: 9 }),
    dry("houseboat", "houseboat", 5.0, 52.2, "still", [0, 0, 0, 0], { tied: true, react: "boat_pass" }),
    dry("cheese_market", "cheese_market", 4.99, 52.62, "still", [0, 0, 0, 0], { tied: true, react: "cheese_roll", piece: false }),
    dry("clogs", "clogs", 4.93, 52.45, "bob", [2, 2, 2, 2], { tied: true, react: "dance", duration: 4 }),
    dry("heron", "heron", 4.67, 52.52, "bob", [2, 2, 2, 2], { react: "fly", duration: 5, piece: false, far: false }),
    dry("stroopwafel", "stroopwafel", 4.86, 51.8, "still", [0, 0, 0, 0], { tied: true, react: "steam" }),
    dry("dike_sheep", "dike_sheep", 5.6, 53.17, "bob", [2, 2, 2, 2], { react: "jump", duration: 5 }),
    sea("skutsje", "skutsje", 5.3, 52.75, "drift", [24, 3, 24, 3], { react: "swim", duration: 16 }),
    dry("greenhouse", "greenhouse", 4.24, 51.93, "still", [0, 0, 0, 0], { tied: true, react: "glow" }),
    dry("barrier", "barrier", 4.17, 51.84, "still", [0, 0, 0, 0], { tied: true, react: "splash" }),
    // what belongs to the Netherlands and the classic map does not draw
    sea("seal", "seal", 5.16, 53.18, "bob", [3, 3, 3, 3], { react: "swim", duration: 5 }),   // the sandbanks of the Wadden Sea
    sea("seal", "seal", 5.34, 53.17, "bob", [3, 3, 3, 3], { react: "swim", duration: 6, far: false }),
    dry("texel_sheep", "sheep", 4.82, 53.1, "bob", [2, 2, 2, 2], { react: "jump", duration: 4.5, far: false }),
    dry("stork", "stork", 5.4, 52.0, "fly", [50, 8, 50, 8], { duration: 15 }),
    dry("stork", "stork", 6.0, 52.9, "fly", [50, 8, 50, 8], { duration: 17, far: false }),
    dry("heron", "heron", 6.0, 52.45, "bob", [2, 2, 2, 2], { duration: 5, far: false }),
    dry("bike", "bike", 5.5, 51.62, "run", [30, 1, 30, 1], { duration: 10, far: false }),
    dry("bike", "bike", 6.3, 53.15, "run", [30, 1, 30, 1], { duration: 11, far: false }),
    sea("sailboat", "sailboat", 5.45, 52.9, "drift", [20, 3, 20, 3], { duration: 17, piece: false }),   // the IJsselmeer
    sea("sailboat", "sailboat", 3.95, 52.35, "drift", [24, 3, 24, 3], { duration: 18, far: false }),
    sea("fishing_boat", "fishing_boat", 4.45, 53.0, "drift", [26, 3, 26, 3], { duration: 14 }),
    sea("gull", "gull", 4.0, 52.7, "fly", [60, 8, 60, 8], { duration: 12 }),
    sea("gull", "gull", 4.5, 52.1, "fly", [60, 8, 60, 8], { duration: 13, far: false }),
    sea("gull", "gull", 5.1, 53.12, "fly", [60, 8, 60, 8], { duration: 11, far: false }),
    sea("gull", "gull", 4.1, 52.6, "fly", [60, 8, 60, 8], { duration: 14, far: false }),
  ];

  // what could be taken for a place: it stands clear of the places and of the route
  const buildings = ["windmill", "greenhouse", "barrier", "houseboat", "cheese_market", "dike_boy"];
  MAPA_GRANDE.registrar("holanda_orden", { texts: "holanda", drawings, buildings, islands, lakes, land, living });
})();
