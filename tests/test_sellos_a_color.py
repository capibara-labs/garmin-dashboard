"""Every stage of an ordered trip has a coloured scene in its stamp (no one-ink fallback), and its ornament grows with the stage."""
import json
import re
import subprocess
from pathlib import Path

import pytest

from viaje import orden
from web import sello_marca

SITE = Path(__file__).resolve().parents[1] / "site"


def dibujar(sellos):
    guion = ["globalThis.window = globalThis; globalThis.VIAJE_MAPA = {};"]
    dibujos = (SITE / "viaje_dibujos.js").read_text(encoding="utf-8")
    mapa = "const VIAJE_MAPA = { esc: (s) => String(s) };"
    pasaporte = (SITE / "viaje_pasaporte.js").read_text(encoding="utf-8")
    guion += [dibujos, mapa, pasaporte, f"console.log(JSON.stringify({json.dumps(sellos)}.map((x) => VIAJE_PASAPORTE.selloSVG(x, 0))));"]
    res = subprocess.run(["node", "-e", "\n".join(guion[1:])], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


@pytest.mark.parametrize("zona", orden.TRIPS)
def test_every_stage_stamp_has_a_coloured_scene_with_known_colours(zona):
    etapas = orden.load(zona)["stages"]
    svgs = dibujar([{"hecho": True, "nombre": e["towns"][-1]["name"], "dibujo": e["towns"][-1]["drawing"], "tinta": "jade"} for e in etapas])
    tokens = set(re.findall(r"--sello-[a-z0-9-]+", (SITE / "tokens.css").read_text(encoding="utf-8")))
    for etapa, svg in zip(etapas, svgs):
        assert 'color-mix(in srgb,currentColor' not in svg, etapa["id"]   # the one-ink drawing is the fallback
        assert not re.search(r"undefined|NaN|\{[a-z]", svg), etapa["id"]
        assert set(re.findall(r"--sello-[a-z0-9-]+", svg)) <= tokens, etapa["id"]


def test_the_ornament_grows_with_the_stage_and_the_camino_keeps_its_colours():
    tintas = [sello_marca.marca_de({"pais": "baja_california"}, r)["tinta"] for r in orden.stage_ids("baja_california")]
    assert tintas == ["jade", "jade", "maya", "maya", "rosa", "rosa", "plata", "plata", "plata"]
    caminando = sello_marca.marca_de({"pais": "baja_california"}, "bc_loreto__caminata")
    assert (caminando["tinta"], caminando["modo"], caminando["nivel"]) == ("rosa", "caminar", None)
    assert {sello_marca.marca_de({"pais": "camino_santiago"}, r)["tinta"] for r in orden.stage_ids("camino_santiago")} == {"camino"}
