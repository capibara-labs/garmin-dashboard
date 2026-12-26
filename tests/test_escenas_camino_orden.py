"""C1: the arrival scenes of the ordered Camino (site/escenas_camino_primitivo.js): Tineo and Melide are new; Lugo and Fisterra are goals and carry the
special touch (pennants and fireworks) under their own ids (`llegada-cp_lugo`, `llegada-cp_fisterra`: the yaml's `scene:`); the old arrivals stay as they were."""
import re

from test_sitio_viaje import SITE, _reproductor, con_node

NUEVAS = ["llegada-tineo", "llegada-melide"]
METAS = ["llegada-cp_lugo", "llegada-cp_fisterra"]
VIEJAS = ["llegada-salas", "llegada-pola_allande", "llegada-grandas", "llegada-lugo", "llegada-santiago", "llegada-fisterra"]


def correr(js):
    fondos = (SITE / "escenas_camino_primitivo.js").read_text(encoding="utf-8")
    return _reproductor(fondos + """
const atributos = (e) => JSON.stringify(todos(e.svg).map((x) => x.attrs));
const banderines = (e) => todos(e.svg).filter((x) => x.attrs && x.attrs.d === "M-9 0H9V16L0 11L-9 16Z").length;
""" + js)


@con_node
def test_new_and_goal_scenes_draw_move_stop_and_only_goals_have_the_touch():
    r = correr("""
const ids = ["llegada-tineo", "llegada-melide", "llegada-cp_lugo", "llegada-cp_fisterra", "llegada-lugo", "llegada-fisterra", "llegada-salas"];
const sale = ids.map((id) => {
  const e = ESCENAS.armar(o({ id, tipo: "llegada" }));
  e.pinta(900); const a = atributos(e); e.pinta(4800); const b = atributos(e); e.pinta(e.dura); const fin = atributos(e); e.pinta(e.dura);
  const malos = todos(e.svg).flatMap((x) => Object.values(x.attrs || {})).map(String).filter((v) => /NaN|undefined|Infinity/.test(v));
  const colores = todos(e.svg).flatMap((x) => (x.attrs ? [x.attrs.fill, x.attrs.stroke, x.attrs["stop-color"]] : [])).filter(Boolean);
  return { id, mueve: a !== b, quieta: fin === atributos(e), malos, colores, banderines: banderines(e) };
});
console.log(JSON.stringify({ propias: ESCENAS.propias(), sale }));
""")
    assert set(NUEVAS + METAS + VIEJAS) <= set(r["propias"])
    definidas = set(re.findall(r"--([\w-]+):", (SITE / "tokens.css").read_text(encoding="utf-8")))
    for x in r["sale"]:
        assert x["mueve"] and x["quieta"] and not x["malos"], x
        for c in x["colores"]:
            m = re.fullmatch(r"var\(--([\w-]+)\)|none|url\(#v-esc-[\w-]+\)", c)
            assert m and (not m.group(1) or m.group(1) in definidas), (x["id"], c)
        assert (x["banderines"] == 11) == (x["id"] in METAS), x["id"]   # the old Lugo and Fisterra keep today's look
