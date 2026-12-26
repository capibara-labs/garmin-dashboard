"""Y1 (docs/PLAN_VIAJES_EN_ORDEN.md): the drawings of the places on the small map of each piece (the strip of the Hoy card) never overlap, for the four
ordered trips. Measured on the real data of every piece, at several card widths, with the real width of each drawing (the strip leaves 56 for each)."""
import json
import re
import subprocess

import pytest

from viaje import orden
from web import viaje_etapas
from test_sitio_viaje import HOY_DOM, SITE, con_node

ANCHO_DIBUJO = 56   # the room `site/viaje_hoy.js` keeps for each drawing (times its scale)
WIDTHS = (280, 300, 320, 360, 390, 430)
MIN_SCALE = 0.5   # smaller than this and a drawing stops being readable


def pieces_of(zone):
    """[(piece number, `lugares` of its Hoy card)] with the real data of the trip, built by the same function the screen uses."""
    routes = {r["id"]: r for r in orden.routes(zone)}
    etapas_json = [{"id": r["id"], "km": r["km"], "km_hechos": 0.0, "salida": r["salida"], "pueblos": r["paradas"]} for r in routes.values()]
    pieces = orden.pieces(zone)
    out = []
    for i, ids in enumerate(pieces):
        hoy = viaje_etapas._hoy(zone, etapas_json, pieces, i, ids[0])
        out.append((i + 1, [{"nombre": x["nombre"], "km": x["km"], "dibujo": x["dibujo"], "tipo": x["tipo"]} for x in hoy["lugares"]], hoy["total"]))
    return out


def _bbox(markup):
    """[x0, x1] of the drawing as SVG text: rects, circles, ellipses and paths (M L H V Q T C S A Z, any case), inside translate/scale groups."""
    xs, stack = [], [(0.0, 1.0)]
    for tag in re.finditer(r"<(/?)(\w+)([^>]*)>", markup):
        closing, name, attrs = tag.groups()
        if name == "g":
            if closing:
                stack.pop()
            else:
                m = re.search(r'translate\(([-\d.]+) ([-\d.]+)\)(?: scale\(([-\d.]+)\))?', attrs)
                tx, k = (float(m.group(1)), float(m.group(3) or 1)) if m else (0.0, 1.0)
                stack.append((stack[-1][0] + stack[-1][1] * tx, stack[-1][1] * k))
            continue
        tx, k = stack[-1]
        num = lambda key: float(re.search(rf'\b{key}="([-\d.]+)"', attrs).group(1))   # noqa: E731
        if name == "rect":
            xs += [tx + k * num("x"), tx + k * (num("x") + num("width"))]
        elif name in ("circle", "ellipse"):
            r = num("r") if name == "circle" else num("rx")
            xs += [tx + k * (num("cx") - r), tx + k * (num("cx") + r)]
        elif name == "path":
            xs += [tx + k * x for x in _path_xs(re.search(r'\bd="([^"]*)"', attrs).group(1))]
    return min(xs), max(xs)


def _path_xs(d):
    xs, x, start = [], 0.0, 0.0
    for command, args in re.findall(r"([MLHVQTCSAZmlhvqtcsaz])([^MLHVQTCSAZmlhvqtcsaz]*)", d):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", args)]
        up, c = command.isupper(), command.upper()
        if c == "H":
            for v in n:
                x = v if up else x + v
                xs.append(x)
        elif c == "V" or c == "Z":
            x = start if c == "Z" else x
        elif c == "A":
            for i in range(0, len(n), 7):
                x = n[i + 5] if up else x + n[i + 5]
                xs.append(x)
        else:
            step = {"M": 2, "L": 2, "T": 2, "Q": 4, "S": 4, "C": 6}[c]
            for i in range(0, len(n), step):
                pair = n[i:i + step]
                absolute = [p if up else x + p for p in pair[0::2]]
                xs += absolute
                x = absolute[-1]
            if c == "M":
                start = x
    return xs


@con_node
def test_drawings_never_overlap_on_the_small_map_of_any_piece_of_the_four_trips():
    data = {zone: pieces_of(zone) for zone in orden.TRIPS}
    assert [len(data[z]) for z in orden.TRIPS] == [4, 2, 3, 4] and set(orden.TRIPS) >= {"baja_california", "camino_santiago", "yucatan_orden", "holanda_orden"}
    fuente = (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    app = (SITE / "app.js").read_text(encoding="utf-8")
    ayuda = app[app.index("function textosOrdenHoy"):app.index("const viajeEnCurso")]
    dibujos_js = (SITE / "viaje_dibujos.js").read_text(encoding="utf-8")
    js = f"""
const dibujos = (0, eval)({json.dumps(dibujos_js)} + "\\n;DIBUJOS");
const data = {json.dumps(data)};
const widths = {json.dumps(WIDTHS)};
const out = [];
for (const [zone, pieces] of Object.entries(data)) {{
  for (const [number, lugares, total] of pieces) {{
    for (const W of widths) {{
      const el = tarjeta();
      el.partes[".vr-dib"].clientWidth = W;
      VIAJE_HOY.pintar(el, {{ ruta_id: zone, ruta: "x", km: 1, total, foto: null, lugares, base: 0, orden: {{ pieza: number, piezas: pieces.length, meta: {{ nombre: "x", km: total }}, etapa: {{ n: 1, de: 9 }} }} }}, 7);
      const svg = el.partes[".vr-dib"].childNodes.find((n) => n.tag === "svg");
      const boxes = svg.childNodes.filter((n) => n.tag === "g" && n.attrs.transform).map((n) => /translate\\(([-\\d.]+) .*scale\\(([-\\d.]+)\\)/.exec(n.attrs.transform).slice(1).map(Number));
      out.push({{ zone, number, W, boxes, count: lugares.length }});
    }}
  }}
}}
const keys = new Set(Object.values(data).flatMap((ps) => ps.flatMap(([, lugares]) => lugares.map((l) => l.dibujo))));
console.log(JSON.stringify({{ out, drawings: Object.fromEntries([...keys].map((k) => [k, dibujos.dib(k)])) }}));
"""
    r = subprocess.run(["node", "-"], input=HOY_DOM + ayuda + fuente + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    out = json.loads(r.stdout)
    widths = {key: _bbox(markup) for key, markup in out["drawings"].items()}
    for key, (x0, x1) in widths.items():
        assert x0 >= -32 and x1 <= 32, (key, x0, x1)   # about the 60 wide box of the list and the medal; the edges are checked against the neighbours below
    lugares_de = {(z, n): lugares for z, ps in data.items() for n, lugares, _ in ps}
    assert len(out["out"]) == len(WIDTHS) * sum(len(v) for v in data.values())
    for case in out["out"]:
        boxes, W = case["boxes"], case["W"]
        assert len(boxes) == case["count"] and len(boxes) <= 9, case["zone"]
        edges = []
        for (x, scale), lugar in zip(boxes, lugares_de[(case["zone"], case["number"])]):
            x0, x1 = widths[lugar["dibujo"]]
            edges.append((x + scale * x0, x + scale * x1))
            assert scale >= MIN_SCALE and edges[-1][0] >= -0.01 and edges[-1][1] <= W + 0.01, (case["zone"], case["number"], W, lugar["nombre"])
        for (a0, a1), (b0, b1) in zip(edges, edges[1:]):
            assert b0 >= a1 - 0.01, (case["zone"], case["number"], W)   # not a pixel of one drawing over the next


def test_the_measure_itself_reads_rects_paths_groups_and_circles():
    x0, x1 = _bbox('<rect x="-20" y="-5" width="40" height="5" fill="x"/><path d="M-24 0L24 0V-8Z" fill="x"/>')
    assert (x0, x1) == (-24, 24)
    assert _bbox('<g transform="translate(10 0) scale(2)"><path d="M0 0Q3 -10 5 -20" fill="none"/></g>') == (10, 20)
    assert _bbox('<circle cx="3" cy="0" r="2" fill="x"/>') == (1, 5)
    assert _bbox('<g transform="translate(-5 0)"><rect x="-24" y="0" width="58" height="2"/></g>') == (-29, 29)
