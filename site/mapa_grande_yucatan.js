// The Yucatán Peninsula on the big map (mapa_grande.js; the format of a scene is in mapa_grande_baja.js): what grows and lives there and
// where, each thing in its habitat. The animals and things of the classic map of Yucatán (viaje/yucatan.yaml `vida`, art in
// mapa_vida_yucatan.js) are taken as they are; the texts are `sitio.viaje.yucatan.<id>` and `<id>_x`. Facts of the new ones:
//   spider monkey https://en.wikipedia.org/wiki/Geoffroy%27s_spider_monkey, iguana https://en.wikipedia.org/wiki/Black_spiny-tailed_iguana,
//   toucan https://en.wikipedia.org/wiki/Keel-billed_toucan, the pier of Progreso: the stage fact of viaje/orden/yucatan_orden.yaml.
// Islands are drawn a little wider than they are (the map is 1 px per ~0.9 km): Holbox is 42 km long and only 1.5 km wide.
(() => {
  if (typeof MAPA_GRANDE === "undefined" || typeof MAPA_VIDA === "undefined" || !MAPA_GRANDE.comun) return;
  const { p, c, linea, ellipse, group } = MAPA_VIDA.kit();
  const wing = (inner) => `<g class="mg-flap">${inner}</g>`;

  const drawings = {
    ...MAPA_GRANDE.comun,
    ceiba_tree: { box: [-14, -36, 14, 0], art: linea("M0 0V-18", "i8", 4) + linea("M0 -10L-6 -16M0 -12L6 -18", "i8", 2)
      + c(-7, -24, 8, "mata") + c(7, -25, 8.5, "mata2") + c(0, -30, 8, "mata") + c(-9, -19, 5, "mata2") + c(10, -19, 5, "mata") },
    henequen: { box: [-14, -16, 14, 0], art: linea("M0 0L-13 -9M0 0L-7 -14M0 0L0 -16M0 0L7 -14M0 0L13 -9", "mata2", 3.4)
      + linea("M0 0L-9 -5M0 0L9 -5", "mata", 3) + linea("M0 -2V-12", "mata", 1.2) },
    selva: { box: [-12, -14, 12, 0], art: c(-5, -4, 5.5, "mata") + c(5, -4, 5.5, "mata2") + c(0, -9, 5, "mata") + c(-8, -2, 3.5, "mata2") },
    cenote_pond: { box: [-13, -8, 13, 2], art: ellipse(0, -2, 13, 6, "i1") + ellipse(0, -2, 9.5, 4, "i5")
      + ellipse(-2, -3, 4, 1.6, "i6", ' opacity="0.6"') },
    iguana: { box: [-22, -12, 20, 1], art: group("mv-p", ellipse(0, -5, 9, 3.6, "i7") + linea("M-8 -5Q-16 -3 -22 -8", "i7", 2.6)
      + linea("M-6 -8L-4 -11L-1 -8L2 -11L5 -8", "mata", 1.6) + ellipse(10, -6, 4.2, 2.8, "i7") + c(11, -7, 0.8, "g10")
      + linea("M-3 -3L-5 1M5 -3L7 1", "mata", 1.8)) },
    spider_monkey: { box: [-16, -26, 14, 1], art: group("mv-p", linea("M-4 -6Q-16 -4 -14 -17Q-12 -24 -6 -20", "i8", 1.8)
      + ellipse(0, -10, 5, 7, "i8") + c(2, -20, 4, "i8") + ellipse(4, -19, 2.4, 2, "i2") + c(3, -21, 0.8, "g10")
      + linea("M-3 -14L-11 -22M3 -14L10 -22M-2 -4L-5 1M3 -4L6 1", "i8", 2)) },
    toucan: { box: [-14, -12, 18, 4], art: group("mv-p", ellipse(0, -2, 6, 3.4, "g10") + c(6, -5, 3.2, "g10")
      + p("M8 -7Q16 -8 18 -2Q12 -3 8 -3Z", "i3") + p("M13 -4Q17 -5 18 -2Q15 -2 13 -4Z", "i4") + c(7, -6, 0.9, "i6")
      + wing(linea("M-2 -3Q-8 -9 -14 -6", "g10", 2.6)) + linea("M-5 -1L-13 2", "g10", 2)) },
  };

  // islands, as outlines in lon/lat (the polygon of the coast of the trip has none)
  const islands = [
    [[-87.42, 21.555], [-87.2, 21.6], [-87.0, 21.625], [-86.97, 21.58], [-87.2, 21.56]],   // Holbox
    [[-87.02, 20.6], [-86.78, 20.56], [-86.68, 20.3], [-86.82, 20.24], [-86.98, 20.38]],   // Cozumel
  ];

  // plants by habitat: henequen where it was grown (around Mérida and Izamal), the jungle in the south, palms on the coasts
  const land = [
    { draw: "henequen", area: [-90.0, 20.55, -88.5, 21.3], n: 46, size: [0.8, 1.05] },
    { draw: "ceiba_tree", area: [-90.2, 17.9, -87.9, 20.0], n: 34, size: [0.8, 1.1] },
    { draw: "selva", area: [-90.6, 17.9, -87.8, 19.6], n: 40, size: [0.8, 1.1] },
    { draw: "palma", area: [-87.6, 19.2, -87.2, 20.7], n: 16, size: [0.75, 0.95] },
    { draw: "palma", area: [-90.3, 21.0, -88.6, 21.32], n: 16, size: [0.75, 0.95] },
    { draw: "palma", area: [-91.2, 18.9, -90.5, 20.5], n: 10, size: [0.75, 0.95] },
    { draw: "palma", area: [-87.05, 20.25, -86.75, 20.6], n: 4, size: [0.7, 0.85] },
    { draw: "cenote_pond", area: [-89.6, 20.3, -88.3, 20.95], n: 8, size: [0.9, 1.1] },
    { draw: "selva", area: [-89.7, 20.3, -88.2, 20.9], n: 14, size: [0.8, 1.1] },
    { draw: "mata", area: [-90.5, 19.7, -89.0, 20.6], n: 22, size: [0.8, 1.2] },
  ];

  const sea = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "sea", move, reach, ...extra });
  const dry = (id, draw, lon, lat, move, reach, extra = {}) => ({ id, draw, at: [lon, lat], domain: "land", move, reach, ...extra });
  const living = [
    // the things of the classic map, each one where it belongs
    sea("chicxulub", "chicxulub", -89.38, 21.47, "still", [0, 0, 0, 0], { tied: true, react: "fire" }),
    sea("whaleshark", "whaleshark", -87.3, 21.85, "drift", [26, 4, 26, 4], { tied: true, react: "swim", duration: 16 }),
    sea("pirates", "pirates", -91.1, 20.54, "drift", [30, 3, 30, 3], { tied: true, react: "cannon_smoke", duration: 15 }),
    sea("turtle", "turtle", -87.05, 20.2, "bob", [4, 4, 4, 4], { react: "swim", duration: 5 }),
    dry("flamingos", "flamingos", -90.3, 20.88, "bob", [3, 3, 3, 3], { tied: true, react: "fly", duration: 4 }),
    dry("jaguar", "jaguar", -89.08, 18.45, "bob", [3, 3, 3, 3], { react: "jump", duration: 4 }),
    dry("train", "train", -89.05, 21.05, "drive", [44, 2, 44, 2], { react: "horn", duration: 13 }),
    dry("hacienda", "hacienda", -89.69, 20.73, "still", [0, 0, 0, 0], { tied: true, react: "walk" }),
    dry("ceiba", "ceiba", -89.38, 20.17, "still", [0, 0, 0, 0], { react: "leaves_fall" }),
    dry("cochinita", "cochinita", -89.36, 21.13, "still", [0, 0, 0, 0], { tied: true, react: "steam" }),
    dry("toh", "toh", -87.79, 20.62, "bob", [3, 3, 3, 3], { react: "fly", duration: 3.5 }),
    dry("hammock", "hammock", -87.75, 20.14, "still", [0, 0, 0, 0], { react: "hammock_swing", piece: false }),
    dry("melipona", "melipona", -88.75, 20.4, "fly", [20, 6, 20, 6], { react: "fly", duration: 6 }),
    dry("alux", "alux", -89.6, 20.02, "bob", [2, 2, 2, 2], { react: "poof", duration: 3 }),   // hidden in the classic map: three spots
    // what belongs to the peninsula and the classic map does not draw
    dry("spider_monkey", "spider_monkey", -89.55, 18.6, "bob", [3, 3, 3, 3], { react: "jump", duration: 3.5 }),
    dry("spider_monkey", "spider_monkey", -88.9, 18.2, "bob", [3, 3, 3, 3], { react: "jump", duration: 4, far: false }),
    dry("toucan", "toucan", -88.2, 18.45, "fly", [40, 8, 40, 8], { react: "fly", duration: 14 }),
    dry("iguana", "iguana", -88.2, 19.5, "run", [14, 1, 14, 1], { react: "gallop", duration: 9 }),
    dry("iguana", "iguana", -88.55, 20.62, "run", [14, 1, 14, 1], { react: "gallop", duration: 10, far: false, piece: false }),
    sea("pelican", "pelican", -89.95, 21.5, "fly", [70, 10, 70, 10], { react: "fly", duration: 20 }),
    sea("pelican", "pelican", -90.55, 20.75, "fly", [50, 10, 50, 10], { react: "fly", duration: 19, far: false }),
    sea("fishing_boat", "fishing_boat", -89.6, 21.62, "drift", [30, 3, 30, 3], { react: "walk", duration: 14 }),   // off Progreso
    sea("fishing_boat", "fishing_boat", -90.8, 19.95, "drift", [26, 3, 26, 3], { duration: 15, far: false }),
    sea("fishing_boat", "fishing_boat", -87.6, 21.95, "drift", [26, 3, 26, 3], { duration: 13, far: false }),
    sea("sailboat", "sailboat", -86.6, 21.1, "drift", [24, 3, 24, 3], { duration: 17 }),
    sea("sailboat", "sailboat", -86.7, 20.1, "drift", [24, 3, 24, 3], { duration: 18, far: false }),
    sea("turtle", "turtle", -87.25, 21.7, "bob", [4, 4, 4, 4], { duration: 5.5, far: false }),
    sea("dolphin", "dolphin", -86.55, 20.7, "leap", [4, 18, 24, 4], { duration: 6, far: false }),
    sea("gull", "gull", -90.1, 21.4, "fly", [70, 8, 70, 8], { duration: 12, far: false }),
    sea("gull", "gull", -86.6, 21.4, "fly", [60, 8, 60, 8], { duration: 13, far: false }),
    sea("gull", "gull", -91.2, 19.3, "fly", [60, 8, 60, 8], { duration: 14, far: false }),
    sea("gull", "gull", -86.9, 19.3, "fly", [60, 8, 60, 8], { duration: 11, far: false }),
  ];

  // what could be taken for a place: it stands clear of the places and of the route
  const buildings = ["hacienda"];
  MAPA_GRANDE.registrar("yucatan_orden", { texts: "yucatan", drawings, buildings, islands, land, living });
})();
