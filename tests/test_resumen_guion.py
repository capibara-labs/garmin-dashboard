"""The script of the animated summary (site/resumen_guion.js, docs/PLAN_POSTALES_Y_RESUMEN.md, phases 11 and 12), run in node over real pieces of the
trips with the same projection and curves the screen uses: the km never go down, the runners never leave the picture nor jump, the names do not
lie on each other and the lengths and taps are those of the approved sample."""
import json
import re
import shutil
import subprocess

import pytest

from test_sitio_arte import SITE
from viaje import orden
from web import viaje_resumen

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="sin node")

FILES = ("vestuario.js", "corredor.js", "viaje_dibujos.js", "mapa_camara.js", "viaje_mapa.js", "viaje_orden.js", "resumen_guion.js")
LENGTHS = {"empezando": (10.6, [6, 8]), "mitad": (11.4, [2.8, 6.7, 9.8]), "llegando": (16, [2.8, 8.4, 13.5])}


def piece(zone, ids, km=None, state="camino", before=None, group=False, size=None, postcard=None):
    """The answer of the server for the stages `ids` of a trip, `km` of them done."""
    data = orden.load(zone)
    place = lambda p, **more: {"id": p["id"], "nombre": p["name"]["es"] if isinstance(p["name"], dict) else p["name"], "dibujo": p["drawing"],  # noqa: E731
                               "lon": p["lon"], "lat": p["lat"], **more}
    stages = [{"id": s["id"], "km": s["km"], "salida": place(s["start"]), "pueblos": [place(t, km=t["km"]) for t in s["towns"]],
               "escena": "llegada"} for s in data["stages"] if s["id"] in ids]
    item = {"etapas": stages, "pais": zone, "nombre": data["name"]["es"], "mapa": {"costa": data["coast"]}}
    lengths = {s["id"]: s["km"] for s in stages}
    total = round(sum(lengths.values()), 1)
    km = total if state == "llegada" else 0 if state == "salida" else round(total / 2 if km is None else km, 1)
    shares = [{"color": 1, "km": km, "nombre": "Ana"}]
    runners = [{"yo": True, "color": 1, "viste": []}]
    if group:
        shares = [{"color": i + 1, "km": round(km / 10, 2), "nombre": f"P{i}"} for i in range(10)]
        runners = [{"yo": not i, "color": i + 1, "viste": []} for i in range(3)]
    rest = 7 if group else 0
    if size:
        runners, rest = [{"yo": not i, "color": i + 1, "viste": []} for i in range(size)], 0
    return viaje_resumen.armar(item, list(ids), lengths, state=state, km=km, total=total, shares=shares, runners=runners,
                               rest=rest, group=group, walking=False, before=before, postcard=postcard)


def cases():
    """Every piece of every trip in its three versions, plus pieces of 1 and 2 stages and the edges."""
    out = {}
    for zone in orden.TRIPS:
        for i, ids in enumerate(orden.pieces(zone)):
            for state in ("salida", "camino", "llegada"):
                out[f"{zone} {i} {state}"] = piece(zone, ids, state=state, group=i == 0)
    first = orden.pieces("yucatan_orden")[0]
    total = piece("yucatan_orden", first)["total"]
    out["one stage"] = piece("yucatan_orden", first[:1])
    out["two stages"] = piece("yucatan_orden", first[:2], state="llegada")
    out["barely started"] = piece("yucatan_orden", first, km=0.1, before=0)
    out["almost there"] = piece("yucatan_orden", first, km=total - 0.1, before=total - 8)
    out["no before"] = piece("yucatan_orden", first, km=total / 3)
    for zone in orden.TRIPS:   # alone and with a crowd of six on screen, in the three versions
        for n in (1, 6):
            for state in ("salida", "camino", "llegada"):
                out[f"{zone} {n} runners {state}"] = piece(zone, orden.pieces(zone)[0], state=state, size=n, group=n > 1)
    out["with postcard"] = piece("yucatan_orden", first, state="llegada", postcard="yucatan_orden/x/p")
    return out


def node(cases_, script):
    source = "".join((SITE / name).read_text(encoding="utf-8") + "\n" for name in FILES)
    program = "globalThis.document = {}; globalThis.window = globalThis;\n" + source + f"""
const CASES = {json.dumps(cases_)};
const G = RESUMEN_GUION;
const scripts = Object.entries(CASES).map(([name, d]) => {{
  const geo = G.geography(d), box = CORREDOR.caja(d.corredores.length, d.resto || 0, 1);
  const nose = CORREDOR.caja(d.corredores.length, 0, 1).x1 - 16;
  return [name, d, G.de(d, {{ line: geo.line, body: {{ x0: box.x0, x1: box.x1, nose }} }}), box, geo];
}});
{script}
"""
    run = subprocess.run(["node", "-"], input=program, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-3000:]
    return json.loads(run.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def films():
    """Every case played at 60 frames a second."""
    return node(cases(), """
const out = {};
const play = (s, box, fade) => {
  let previous = null, km = 0, jump = 0, grow = 0, back = 0;
  const outside = [];
  for (let t = 0; t <= s.duration + 1e-9; t += 1 / 60) {
    const f = s.frameAt(t, fade), r = f.runner;
    if (f.km < km - 1e-9) back += 1;
    km = f.km;
    if (previous) {
      jump = Math.max(jump, Math.hypot(r.x - previous.x, r.y - previous.y));
      grow = Math.max(grow, Math.abs(Math.log(r.size / previous.size)));
    }
    previous = r;
    if (r.x + box.x0 * r.size < -1e-6 || r.x + box.x1 * r.size > 360 + 1e-6 || r.y - 75 * r.size < -1e-6 || r.y > G.HIGH) {
      outside.push(t.toFixed(2));
    }
    if (!f.view.w || [f.view.x, f.view.y, f.view.w].some((v) => !Number.isFinite(v))) outside.push("nan " + t.toFixed(2));
  }
  return { jump, grow, back, outside: outside.slice(0, 5), end: km };
};
for (const [name, d, s, box] of scripts) {
  const cues = [s.cues.top, s.cues.low].map((list) => list.map((c) => c[0]));
  const at = (t) => s.frameAt(t).city;
  const arrival = s.cities.find((c) => c.halt);
  const ribbon = arrival && { enter: at(arrival.enter).past, halt: at(arrival.halt).past, breakAt: s.breakAt, open: at(s.duration).open,
    at: [arrival.enter, arrival.halt] };
  out[name] = { ...play(s, box, null), slow: play(s, box, new Set(s.zooms.map((z) => z.id))), version: s.version, duration: s.duration,
    skips: s.skips, total: d.total, km: d.km, cues, titles: s.cues.top.map((c) => c[1].key), ribbon: ribbon || null,
    cities: s.cities.map((c) => c.id), zooms: s.zooms.map((z) => z.id), card: s.card, low: s.cues.low.map((c) => c[2] && c[2].key),
    taps: [0, 3, s.duration].map((t) => s.skipFrom(t)) };
}
console.log(JSON.stringify(out));
""")


def test_lengths_taps_and_versions(films):
    for name, film in films.items():
        duration, skips = LENGTHS[film["version"]]
        assert (film["duration"], film["skips"]) == (duration, skips), name
        assert film["taps"] == [skips[0], next((s for s in skips if s > 3.1), duration), 0], name
    assert {f["version"] for f in films.values()} == set(LENGTHS)


def test_the_km_never_go_down_and_end_where_they_should(films):
    for name, film in films.items():
        assert film["back"] == 0, name
        assert film["end"] == pytest.approx({"empezando": 0, "mitad": film["km"], "llegando": film["total"]}[film["version"]]), name


def test_the_runners_stay_in_the_picture_and_never_jump(films):
    """Over the whole time line, between the map and the cities too, zooming or with the plain fade of a slow phone."""
    for name, film in films.items():
        for way in (film, film["slow"]):
            assert way["outside"] == [], name
            assert way["jump"] <= 24, (name, way["jump"])
            assert way["grow"] <= 0.08, (name, way["grow"])


def test_cities_only_at_the_start_and_on_arriving(films):
    expected = {"empezando": (["salida"], ["salida:in", "salida:out"]), "mitad": (["salida"], ["salida:out"]),
                "llegando": (["salida", "llegada"], ["salida:out", "llegada:in"])}
    for name, film in films.items():
        assert (film["cities"], film["zooms"]) == expected[film["version"]], name


def test_the_ribbon_breaks_when_the_first_one_gets_there(films):
    for name, film in films.items():
        ribbon = film["ribbon"]
        assert bool(ribbon) == (film["version"] == "llegando"), name
        if ribbon:
            enter, halt = ribbon["at"]
            assert ribbon["enter"] < 0 < ribbon["halt"], (name, ribbon)
            assert enter < ribbon["breakAt"] < halt and ribbon["open"] == 1, (name, ribbon)


def test_with_and_without_a_postcard(films):
    with_card, without = films["with postcard"], films["yucatan_orden 6 runners llegada"]
    assert with_card["card"]["at"] == [12.4, 13.6] and without["card"]["at"] is None and with_card["card"]["seal"] == without["card"]["seal"]
    assert with_card["titles"][-1] == "sitio.resumen.postal_mi" and with_card["low"][-1] == "sitio.resumen.toca_postal"
    assert without["titles"][-1] == "sitio.resumen.llegamos" and "sitio.resumen.toca_postal" not in without["low"]
    assert films["yucatan_orden 0 camino"]["card"] is None


def test_titles_never_come_on_top_of_each_other(films):
    for name, film in films.items():
        for times in film["cues"]:
            assert times == sorted(times) and times[0] == 0, name
            assert all(b - a >= 0.4 for a, b in zip(times, times[1:], strict=False)), (name, times)


def test_names_on_the_map_do_not_overlap(films):
    boxes = node(cases(), """
const out = {};
for (const [name, d, s, box, geo] of scripts) {
  const y0 = s.cam[s.cam.length - 1].cy - G.FULL * G.VIEW_RATIO * 0.56;
  out[name] = Object.entries(s.names).map(([index, spot]) => {
    const stop = s.stops[index], q = G.pointAt(geo.line, stop.km).q, half = stop.nombre.length * 4 + 4;
    const x = q[0] * 0.9 + spot.dx, y = (q[1] - y0) * 0.9 + spot.dy;
    return [stop.nombre, x - half, x + half, y - 12, y + 4];
  });
}
console.log(JSON.stringify(out));
""")
    for name, labels in boxes.items():
        for i, a in enumerate(labels):
            assert a[1] >= 0 and a[2] <= 360, (name, a)
            for b in labels[i + 1:]:
                assert not (a[1] < b[2] and a[2] > b[1] and a[3] < b[4] and a[4] > b[3]), (name, a[0], b[0])


def test_no_name_stands_under_the_runners_where_the_film_ends(films):
    hits = node(cases(), """
const out = {};
for (const [name, d, s, box, geo] of scripts) {
  const f = s.frameAt(s.duration), r = f.runner;
  const pack = [r.x + box.x0 * r.size, r.x + box.x1 * r.size, r.y - 75 * r.size, r.y];
  const under = Object.entries(s.names).filter(([index, spot]) => {
    const stop = s.stops[index], q = G.pointAt(geo.line, stop.km).q, half = stop.nombre.length * 4 + 4;
    const x = (q[0] - f.view.x) / f.px + spot.dx, y = (q[1] - f.view.y) / f.px + spot.dy;
    return !f.city && x - half < pack[1] && x + half > pack[0] && y - 12 < pack[3] && y + 4 > pack[2];
  }).map(([index]) => s.stops[index].nombre);
  if (under.length) out[name] = under;
}
console.log(JSON.stringify(out));
""")
    assert hits == {}, hits


def test_what_it_says(films):
    keys = lambda name: [k.removeprefix("sitio.resumen.") for k in films[name]["titles"]]  # noqa: E731
    assert keys("yucatan_orden 0 salida") == ["de_a", "lugar", "arrancamos", "primera_parada"]
    assert keys("one stage")[-1] == "de_a" and "voy_para" in keys("one stage")
    assert "ya_pase" in keys("two stages") or "ya_se_ve" in keys("two stages")
    assert keys("yucatan_orden 0 llegada")[-1] == "llegamos" and keys("yucatan_orden 1 llegada")[-1] == "llegue"
    assert "vamos_para" in keys("yucatan_orden 0 camino") and "voy_para" in keys("yucatan_orden 1 camino")


def test_a_long_piece_counts_places_and_names_only_the_next_one():
    ids = orden.pieces("camino_santiago")[0]
    d = piece("camino_santiago", ids, state="llegada")
    assert d["contar"]
    out = node({"c": d}, """
const [, d, s] = scripts[0];
console.log(JSON.stringify({ keys: s.cues.top.map((c) => c[1].key), named: s.stops.filter((x) => x.named).map((x) => x.nombre),
  close: s.stops.filter((x) => x.close).length, towns: s.stops.filter((x) => x.town).length }));
""")
    assert any(k.endswith((".ya_n", ".ya_1")) for k in out["keys"]) and not any(k.endswith(".ya_pase") for k in out["keys"])
    assert out["named"] == ["Oviedo", "Lugo"] and out["close"] == 4 and out["towns"] == len(d["paradas"]) - 6


def test_a_walking_trip_never_says_it_was_run():
    ids = orden.pieces("yucatan_orden")[0]
    d = piece("yucatan_orden", ids, state="llegada", postcard="yucatan_orden/x/p")
    out = node({"solo": {**d, "caminar": True}, "group": {**d, "caminar": True, "grupo": True}}, """
console.log(JSON.stringify(scripts.map(([, , s]) => JSON.stringify(s.cues) + JSON.stringify(s.card))));
""")
    assert "carta_camine" in out[0] and "carta_caminamos" in out[1] and not any("carta_corri" in text for text in out)
    for code, ran in (("es", r"\b[Cc]orr"), ("en", r"\b[Rr](an|un)\b")):
        texts = json.loads((SITE / "i18n" / f"{code}.json").read_text(encoding="utf-8"))
        said = {k for k, v in texts.items() if k.startswith("sitio.resumen.") and re.search(ran, v)}
        assert said == {"sitio.resumen.carta_corri", "sitio.resumen.carta_corrimos"}, (code, said)
