"""Y1: the arrival scenes of the ordered Yucatán and Holanda (site/escenas_yucatan.js, site/escenas_holanda.js): the four new stamp places have their own
(Holbox, Playa del Carmen, Texel, Utrecht) and every goal carries the special touch (pennants and fireworks) under its own id (the yaml's `scene:`);
the old arrivals stay as they were."""
import re

from viaje import orden
from test_sitio_viaje import SITE, _reproductor, con_node

NUEVAS = ["llegada-holbox", "llegada-playa_del_carmen", "llegada-texel", "llegada-utrecht"]
METAS = ["llegada-yu_chichen_itza", "llegada-yu_bacalar", "llegada-yu_merida", "llegada-ho_maastricht", "llegada-ho_giethoorn", "llegada-ho_amsterdam",
         "llegada-ho_la_haya"]
VIEJAS = ["llegada-chichen_itza", "llegada-bacalar", "llegada-merida", "llegada-maastricht", "llegada-giethoorn", "llegada-amsterdam", "llegada-la_haya"]


def correr(js):
    fondos = "".join((SITE / n).read_text(encoding="utf-8") for n in ("escenas_yucatan.js", "escenas_holanda.js"))
    return _reproductor(fondos + """
const atributos = (e) => JSON.stringify(todos(e.svg).map((x) => x.attrs));
const banderines = (e) => todos(e.svg).filter((x) => x.attrs && x.attrs.d === "M-9 0H9V16L0 11L-9 16Z").length;
""" + js)


def test_every_stamp_place_and_goal_of_the_two_trips_has_an_arrival_scene_id():
    scenes = set()
    for zone in ("yucatan_orden", "holanda_orden"):
        for stage in orden.load(zone)["stages"]:
            scenes.add("llegada-" + stage["scene"])
    assert set(NUEVAS + METAS) <= scenes   # every new place and goal is reached by its own id
    old = {"llegada-" + s["towns"][-1]["id"] for z in ("yucatan_orden", "holanda_orden") for s in orden.load(z)["stages"] if not s["goal"]}
    assert old - set(NUEVAS) <= {"llegada-progreso", "llegada-izamal", "llegada-cancun", "llegada-campeche", "llegada-kinderdijk", "llegada-groninga",
                                 "llegada-keukenhof"}   # the others already had theirs


@con_node
def test_new_and_goal_scenes_draw_move_stop_and_only_goals_have_the_touch():
    r = correr("""
const ids = %s;
const sale = ids.map((id) => {
  const e = ESCENAS.armar(o({ id, tipo: "llegada" }));
  e.pinta(900); const a = atributos(e); e.pinta(4800); const b = atributos(e); e.pinta(e.dura); const fin = atributos(e); e.pinta(e.dura);
  const malos = todos(e.svg).flatMap((x) => Object.values(x.attrs || {})).map(String).filter((v) => /NaN|undefined|Infinity/.test(v));
  const colores = todos(e.svg).flatMap((x) => (x.attrs ? [x.attrs.fill, x.attrs.stroke, x.attrs["stop-color"]] : [])).filter(Boolean);
  return { id, mueve: a !== b, quieta: fin === atributos(e), malos, colores, banderines: banderines(e) };
});
console.log(JSON.stringify({ propias: ESCENAS.propias(), sale }));
""" % str(NUEVAS + METAS + VIEJAS).replace("'", '"'))
    assert set(NUEVAS + METAS + VIEJAS) <= set(r["propias"])
    definidas = set(re.findall(r"--([\w-]+):", (SITE / "tokens.css").read_text(encoding="utf-8")))
    for x in r["sale"]:
        assert x["mueve"] and x["quieta"] and not x["malos"], x
        for c in x["colores"]:
            m = re.fullmatch(r"var\(--([\w-]+)\)|none|url\(#v-esc-[\w-]+\)", c)
            assert m and (not m.group(1) or m.group(1) in definidas), (x["id"], c)
        assert (x["banderines"] == 11) == (x["id"] in METAS), x["id"]   # the old arrivals keep today's look
