// The Camino de Santiago (Oviedo to Fisterra) on the big map (mapa_grande.js; the format of a scene is in mapa_grande_baja.js): what grows
// and lives along it and where, each thing in its habitat. The animals and things of the classic map of the Camino Primitivo
// (viaje/camino_primitivo.yaml `vida`, art in mapa_vida_camino_primitivo.js) are taken as they are; the texts are
// `sitio.viaje.camino.<id>` and `<id>_x`. Facts of the new ones: the dolphins https://en.wikipedia.org/wiki/Common_bottlenose_dolphin
// (they live in groups and call each other with whistles) and the boat of Fisterra https://en.wikipedia.org/wiki/Finisterre,_Spain
// (the name comes from the Latin «finis terrae», the end of the earth, and it is a fishing port).
(() => {
  if (typeof MAPA_GRANDE === "undefined" || typeof MAPA_VIDA === "undefined" || !MAPA_GRANDE.comun) return;
  const { p, c, linea, r } = MAPA_VIDA.kit();

  const drawings = {
    ...MAPA_GRANDE.comun,
    oak: { box: [-14, -30, 14, 0], art: linea("M0 0V-12", "i8", 4) + linea("M0 -9L-6 -14M0 -10L6 -15", "i8", 2)
      + c(-7, -19, 8, "mata") + c(7, -20, 8.5, "mata2") + c(0, -25, 7.5, "mata") + c(-9, -14, 4.5, "mata2") + c(10, -14, 4.5, "mata") },
    eucalyptus: { box: [-8, -36, 8, 0], art: linea("M0 0V-22", "i1", 2.6) + linea("M0 -14L-7 -22M0 -18L6 -28M0 -22L-3 -33", "mata2", 2)
      + linea("M-7 -22L-7 -16M6 -28L7 -22M-3 -33L-4 -27", "mata", 1.5) + c(0, -34, 3, "mata2") },
    vineyard: { box: [-22, -9, 22, 2], art: [-16, -8, 0, 8, 16].map((x) => linea(`M${x - 4} 1Q${x} -7 ${x + 4} 1`, "mata2", 3.4)
      + linea(`M${x} 1V-8`, "i8", 1.2)).join("") + linea("M-20 -6H20", "i8", 0.8) },
    farm_hill: { box: [-24, -17, 26, 0], art: p("M-24 0Q-12 -17 0 -14Q14 -17 26 0Z", "colina") + p("M-14 -5Q-8 -10 -2 -6L-4 -3Z", "i7") },
  };

  const land = [
    { draw: "hill", area: [-7.0, 43.0, -5.8, 43.3], n: 8, size: [0.9, 1.1] },
    { draw: "hill", area: [-6.6, 42.5, -5.7, 43.0], n: 8, size: [0.9, 1.1] },
    { draw: "hill", area: [-7.8, 41.5, -6.0, 42.6], n: 10, size: [0.9, 1.1] },
    { draw: "eucalyptus", area: [-9.2, 41.4, -8.0, 43.15], n: 34, size: [0.8, 1.05] },
    { draw: "eucalyptus", area: [-6.4, 43.3, -5.5, 43.55], n: 10, size: [0.8, 1.05] },
    { draw: "oak", area: [-8.8, 41.3, -6.6, 43.0], n: 60, size: [0.8, 1.1] },
    { draw: "oak", area: [-6.5, 43.2, -5.6, 43.5], n: 10, size: [0.8, 1.1] },
    { draw: "chestnut", area: [-7.5, 42.7, -6.4, 43.25], n: 14, size: [0.55, 0.7] },
    { draw: "vineyard", area: [-8.7, 41.6, -7.7, 42.6], n: 14, size: [0.9, 1.1] },
    { draw: "horreo", area: [-7.9, 43.0, -5.9, 43.4], n: 5, size: [0.55, 0.7] },
    { draw: "horreo", area: [-9.1, 42.8, -8.2, 43.1], n: 2, size: [0.55, 0.7] },
    { draw: "bell_cow", area: [-7.9, 42.85, -6.9, 43.4], n: 8, size: [0.7, 0.9] },
    { draw: "bell_cow", area: [-6.4, 43.2, -5.6, 43.5], n: 5, size: [0.7, 0.9] },
    { draw: "sheep", area: [-7.4, 41.7, -6.3, 43.3], n: 12, size: [0.9, 1.1] },
    { draw: "mata", area: [-9.2, 41.3, -5.6, 43.5], n: 70, size: [0.8, 1.2] },
    { draw: "roca", area: [-7.2, 41.6, -5.8, 43.2], n: 14, size: [0.8, 1.3] },
  ];

  const sea = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "sea", move, reach, ...extra });
  const dry = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "land", move, reach, ...extra });
  const living = [
    // the things of the classic map, each one where it belongs
    dry("meiga", "meiga", -7.9, 43.23, "bob", [3, 3, 3, 3], { react: "fly", duration: 4 }),
    dry("trasgu", "trasgu", -6.2, 43.22, "bob", [2, 2, 2, 2], { react: "poof", duration: 3 }),
    dry("horreo", "horreo", -7.67, 43.25, "still", [0, 0, 0, 0], { tied: true, react: "open_doors" }),
    dry("bell_cow", "bell_cow", -7.43, 43.31, "bob", [2, 2, 2, 2], { react: "bells", duration: 5 }),
    dry("arrow", "arrow", -6.56, 43.42, "still", [0, 0, 0, 0], { tied: true, react: "glow" }),
    dry("pilgrim", "pilgrim", -8.33, 42.93, "still", [0, 0, 0, 0], { react: "walk" }),
    dry("chestnut", "chestnut", -7.15, 43.31, "still", [0, 0, 0, 0], { react: "leaves_fall", far: false }),
    dry("queimada", "queimada", -8.6, 43.0, "still", [0, 0, 0, 0], { tied: true, react: "fire" }),
    dry("cruceiro", "cruceiro", -7.71, 43.08, "still", [0, 0, 0, 0], { tied: true, react: "glow" }),
    dry("cider", "cider", -6.02, 43.24, "still", [0, 0, 0, 0], { tied: true, react: "bottle_pour" }),
    dry("hospital", "hospital", -6.71, 43.42, "still", [0, 0, 0, 0], { tied: true, react: "fog", far: false }),
    dry("asturcon", "asturcon", -6.88, 43.4, "bob", [3, 3, 3, 3], { react: "gallop", duration: 4, far: false }),
    dry("wolf", "wolf", -6.45, 43.05, "bob", [3, 3, 3, 3], { react: "howl", duration: 4 }),
    // what belongs to the Camino and the classic map does not draw
    sea("dolphins", "dolphin", -9.45, 43.0, "leap", [4, 18, 24, 4], { react: "jump", duration: 5.5 }),   // off Fisterra
    sea("dolphins", "dolphin", -6.6, 43.8, "leap", [4, 18, 24, 4], { react: "jump", duration: 6, far: false }),
    sea("fishing_boat", "fishing_boat", -9.5, 42.82, "drift", [26, 3, 26, 3], { react: "walk", duration: 14 }),   // Fisterra
    sea("fishing_boat", "fishing_boat", -5.8, 43.75, "drift", [26, 3, 26, 3], { duration: 15 }),   // Gijón
    sea("fishing_boat", "fishing_boat", -7.4, 43.85, "drift", [26, 3, 26, 3], { duration: 13, far: false }),
    sea("sailboat", "sailboat", -6.9, 43.75, "drift", [24, 3, 24, 3], { duration: 18, far: false }),
    sea("sailboat", "sailboat", -9.3, 43.2, "drift", [20, 3, 20, 3], { duration: 17, far: false }),
    dry("pilgrim", "pilgrim", -6.3, 43.36, "run", [18, 1, 18, 1], { duration: 12 }),
    dry("pilgrim", "pilgrim", -7.9, 42.9, "run", [18, 1, 18, 1], { duration: 13, far: false }),
    dry("bell_cow", "bell_cow", -7.0, 43.22, "bob", [2, 2, 2, 2], { duration: 5.5, far: false }),
    dry("sheep", "sheep", -6.6, 43.15, "bob", [2, 2, 2, 2], { duration: 4.5 }),
    dry("sheep", "sheep", -7.2, 42.95, "bob", [2, 2, 2, 2], { duration: 5, far: false }),
    dry("stork", "stork", -8.1, 43.05, "fly", [50, 8, 50, 8], { duration: 15 }),
    dry("stork", "stork", -6.0, 43.4, "fly", [50, 8, 50, 8], { duration: 17, far: false }),
    sea("dolphins", "dolphin", -7.5, 43.85, "leap", [4, 18, 24, 4], { react: "jump", duration: 6 }),
    sea("fishing_boat", "fishing_boat", -8.4, 43.8, "drift", [26, 3, 26, 3], { duration: 16 }),
    sea("gull", "gull", -6.2, 43.7, "fly", [70, 8, 70, 8], { duration: 12 }),
    sea("gull", "gull", -9.4, 42.9, "fly", [60, 8, 60, 8], { duration: 11, far: false }),
    sea("gull", "gull", -8.0, 43.85, "fly", [70, 8, 70, 8], { duration: 13, far: false }),
  ];

  // the name of Santiago de Compostela is long: the map writes this one (a short name next to the place)
  const short = { santiago: "sitio.viaje.camino.santiago_corto" };
  // what could be taken for a place: it stands clear of the places and of the route
  const buildings = ["horreo", "arrow", "cruceiro", "hospital"];
  MAPA_GRANDE.registrar("camino_santiago", { texts: "camino", drawings, buildings, land, living, short });
})();
