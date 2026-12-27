"""Which drawing is which city (Pedro, 2026-12-26: the dam of Grandas de Salime stood far from its dot): on the big map of every trip the drawing
of a place touches its dot, nothing that looks like a place stands near one, and the runners look where the route goes."""
import pytest

from test_mapa_corredores import KM, grupo_en_orden, viaje_activo
from test_mapa_grande import ZONES, persona_en
from test_viaje_orden_pantalla import abrir

SHAPES = """
const base = MAPA_GRANDE.ultimo.trip, scene = MAPA_GRANDE.scenes[base.pais];
const gapTo = (box, [x, y]) => Math.hypot(Math.max(box[0] - x, 0, x - box[2]), Math.max(box[1] - y, 0, y - box[3]));
const at = (index, share) => { const trip = JSON.parse(JSON.stringify(base));
  trip.etapas.forEach((e, i) => { e.estado = i < index ? "hecha" : i === index ? "en_curso" : "abierta";
    e.km_hechos = i < index ? e.km : i === index ? e.km * share : 0; });
  trip.ruta_actual = trip.etapas[index].id; return trip; };
"""


@pytest.mark.parametrize("zona", list(ZONES))
def test_every_drawing_touches_its_own_dot_and_no_building_of_the_scenery_is_near_a_place(web_ctx, zona):
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", SHAPES + """
const bad = [], missing = {}; let drawn = 0, smallest = 1, towns = 0, townsAll = 0, farNames = 0;
[320, 390, 430].forEach((w) => [["inline", [w - 32, 278], true], ["page", [w - 64, Math.round((w - 64) * 440 / 360)], false], ["full", [w, 620], false]]
  .forEach(([where, frame, only]) => [0, Math.floor(base.etapas.length / 2), base.etapas.length - 1].forEach((index) => ["NEAR", "FAR"].forEach((name) => {
    if (only && name === "FAR") return;
    const trip = at(index, 0.6);
    const next = trip.etapas[index + 1];
    const mode = { ...MAPA_GRANDE[name], only: only ? [trip.ruta_actual, ...(next ? [next.id] : [])] : null };
    const built = MAPA_GRANDE.plan(trip, scene, mode, frame);
    const say = `${w} ${where} ${name} ${index}`;
    const dots = [...built.nodes.map((n) => [n.x, n.y, n.id]), [...built.geo.toXY(base.etapas[0].salida.lon, base.etapas[0].salida.lat), "start"],
      ...trip.etapas.flatMap((e) => e.pueblos.slice(0, -1).map((t) => [...built.geo.toXY(t.lon, t.lat), t.id]))];
    [...built.stagePlaces, ...built.towns].forEach((p) => {
      drawn += 1; if (p.shrink < smallest) smallest = p.shrink;
      const own = gapTo(p.box, p.anchor) - p.radius;
      if (own > 2) bad.push(`${say}: ${p.id} is ${own.toFixed(1)} px from its dot`);
      dots.filter(([x, y]) => Math.hypot(x - p.anchor[0], y - p.anchor[1]) > 1).forEach((d) => {
        if (gapTo(p.box, d) <= gapTo(p.box, p.anchor)) bad.push(`${say}: ${p.id} is nearer to ${d[2]}`); });
    });
    towns += built.towns.length; townsAll += trip.etapas.filter(built.shown).reduce((n, e) => n + e.pueblos.length - 1, 0);
    const lacks = built.nodes.filter((n) => !built.stagePlaces.some((p) => p.id === n.id)).map((n) => n.id);
    lacks.forEach((id) => { missing[`${name} ${id}`] = (missing[`${name} ${id}`] || 0) + 1; });
    farNames += built.labels.filter((l) => l.far || l.leader).length;
    const least = name === "NEAR" ? 70 : 26;
    const buildings = [...built.decor.filter((d) => scene.buildings && scene.buildings.includes(d.name)).map((d) => [d.name, d.box]),
      ...built.living.filter((l) => scene.buildings && scene.buildings.includes(l.thing.draw)).map((l) => [l.thing.draw, l.box])];
    buildings.forEach(([what, box]) => dots.forEach((d) => { if (gapTo(box, d) < least - 0.5) bad.push(`${say}: ${what} near ${d[2]}`); }));
  }))));
return { bad, missing, drawn, smallest, towns: [towns, townsAll], farNames };
""")
    print(zona, {k: v for k, v in out.items() if k != "bad"})
    assert out["bad"] == [], (len(out["bad"]), out["bad"][:12])
    assert out["drawn"] > 150 and out["towns"][0] >= out["towns"][1] * 0.6, out
    assert not [k for k in out["missing"] if k.startswith("NEAR")], out["missing"]


@pytest.mark.parametrize("zona", list(ZONES))
def test_the_runners_look_where_the_route_goes(web_ctx, zona):
    m, cl = persona_en(web_ctx, zona, ZONES[zona])
    out = abrir(m, cl, "#viaje/mio", SHAPES + """
return base.etapas.flatMap((e, i) => [0, 0.5, 1].map((share) => {
  const built = MAPA_GRANDE.plan(at(i, share), scene, MAPA_GRANDE.FAR, [360, 440]);
  const [first, last] = [e.salida, e.pueblos[e.pueblos.length - 1]];
  return { id: e.id, share, facing: built.facing, lon: last.lon - first.lon, lat: last.lat - first.lat, towns: e.pueblos.length };
}));
""")
    for r in out:
        assert r["facing"] in (1, -1)
        if r["towns"] == 1 and abs(r["lon"]) > abs(r["lat"]):   # one straight leg, more sideways than up or down
            assert r["facing"] == (1 if r["lon"] > 0 else -1), r
    if zona == "camino_santiago":
        assert [r["facing"] for r in out].count(-1) >= len(out) - 2, out   # the Camino goes west
    else:
        assert {r["facing"] for r in out} == {1, -1}


def test_the_painted_runner_is_turned_and_its_face_is_not_mirrored(web_ctx):
    m, cl = persona_en(web_ctx, "camino_santiago", 5.0)
    out = abrir(m, cl, "#viaje/mio", """
const squad = document.querySelector(".mg-mono .v-peloton");
return { turned: squad.innerHTML.includes("scale(-"), transforms: [...squad.querySelectorAll("g")].map((g) => g.getAttribute("transform")).filter((t) => t && t.includes("scale(-")).slice(0, 4) };
""")
    assert out["turned"] and any("scale(-0.825" in t for t in out["transforms"]), out


def test_the_page_map_shows_dotted_the_rest_of_the_stage_and_the_next_one_with_their_towns(web_ctx):
    m, cl = persona_en(web_ctx, "yucatan_orden", 5.0)
    out = abrir(m, cl, "#viaje/mio", """
const map = MAPA_GRANDE.obtener(MAPA_GRANDE.ultimo.trip, { ...MAPA_GRANDE.ultimo.ops, estado: {}, frame: [358, 278], onlyCurrent: true });
const { built, fixed } = map.built.near;
const whole = MAPA_GRANDE.plan(map.trip, map.scene, MAPA_GRANDE.NEAR, [358, 278]);
return { dotted: (fixed.innerHTML.match(/stroke-dasharray/g) || []).length, labels: built.labels.map((l) => l.id).concat(built.dropped),
  shown: map.trip.etapas.filter(built.shown).map((e) => e.id), all: map.trip.etapas.filter(whole.shown).length };
""")
    assert out["dotted"] == 2 and out["shown"] == ["yu_progreso", "yu_izamal"] and out["all"] == 9
    assert {"dzibilchaltun", "chicxulub", "tixkokob", "hoctun"} <= set(out["labels"]) and "tulum" not in out["labels"]


def test_the_done_trail_of_a_group_has_the_colours_of_the_bar_in_proportion(web_ctx):
    km = {"Ana": 30.0, "Beto": 25.0, "Carla": 20.0}
    m = grupo_en_orden(web_ctx, km)   # 75 km: Progreso (58) done, 17 into Izamal
    trip = viaje_activo(m)
    done, now = trip["etapas"][0], trip["etapas"][1]
    assert done["hecha"] and sum(x["km"] for x in done["reparto"]) == pytest.approx(58, abs=0.2)
    assert sum(x["km"] for x in now["reparto"]) == pytest.approx(17, abs=0.2)
    assert [x["km"] for x in done["reparto"]] == sorted((x["km"] for x in done["reparto"]), reverse=True)
    assert "reparto" not in trip["etapas"][2]


def test_the_painted_trail_is_split_by_person_alone_it_has_one_colour_and_it_grows_in_colours(web_ctx):
    m, cl = persona_en(web_ctx, "yucatan_orden", 10.0)
    out = abrir(m, cl, "#viaje/mio", """
const trip = JSON.parse(JSON.stringify(MAPA_GRANDE.ultimo.trip));
const paint = (t, grupo) => { const map = MAPA_GRANDE.obtener(t, { ...MAPA_GRANDE.ultimo.ops, grupo, estado: {} });
  return [...map.built.near.fixed.querySelectorAll("[data-hecho]")].map((p) => [p.getAttribute("stroke"), Number(p.getAttribute("data-from")), Number(p.getAttribute("data-to"))]); };
const alone = paint(trip, false);
trip.etapas[0].reparto = [{ color: 3, km: 6 }, { color: 1, km: 3 }, { color: 0, km: 1 }];
const group = paint(trip, true);
return { alone, group, done: trip.etapas[0].km_hechos };
""")
    km = out["done"]
    assert out["alone"] == [["var(--viaje-camino)", 0, km], ["var(--accent)", 0, km]]
    assert [x[0] for x in out["group"]] == ["var(--viaje-camino)", "var(--viaje-g3)", "var(--viaje-g1)", "var(--viaje-g0)"]
    assert [round(x[2] / km, 2) for x in out["group"]] == [1, 0.6, 0.9, 1] and out["group"][2][1] == out["group"][1][2]


def test_who_left_is_in_gray_and_last(web_ctx):
    import sqlalchemy as sa
    from web.modelos import MiembroGrupo
    m = grupo_en_orden(web_ctx, KM)
    with web_ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Dani"]).values(pausado=True))
        db.commit()
    reparto = viaje_activo(m)["etapas"][0]["reparto"]
    assert reparto[-1]["color"] == 0 and reparto[-1]["km"] >= 12 and all(x["color"] for x in reparto[:-1])
