"""Content and structure of the postcards (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 4): every yaml that exists is checked (none is fine), the loader
and the photo route are checked with a folder of the tests' own."""
import copy
import re
from pathlib import Path

import pytest
import yaml
from PIL import Image

from postales_ayudas import content, entry, jpeg
from viaje import orden, postales
from web import sitio

ROOT = Path(__file__).parent.parent
PHOTOS = ROOT / "site" / "postales"
FILES = sorted((ROOT / "viaje" / "postales").glob("*.yaml"))
LICENSE = re.compile(r"CC0( 1\.0)?|Public domain|Dominio público|CC BY(-SA)? [1-4]\.\d( [a-z]{2})?")
MAX_SIDE, MAX_BYTES = 1200, 160 * 1024


def _read(path: Path) -> dict:
    return postales.validar(yaml.safe_load(path.read_text(encoding="utf-8")))


@pytest.mark.parametrize("path", FILES, ids=[f.stem for f in FILES])
def test_each_file_is_a_trip_with_its_own_places(path):
    assert path.stem in orden.TRIPS
    entries = _read(path)
    stamps, towns = set(postales.fines(path.stem)), {t["id"] for t in postales.pueblos(path.stem)}
    for place, item in entries.items():
        assert place in stamps | towns, f"{place} is not a place of {path.stem}"
        assert (item["tipo"] == "pueblo") == (place in towns), f"{place}: a town is `tipo: pueblo`, a place with a stamp is not"


@pytest.mark.parametrize("path", FILES, ids=[f.stem for f in FILES])
def test_each_photo_exists_is_light_clean_and_free_to_use(path):
    for place, item in _read(path).items():
        for photo in item["fotos"]:
            where = f"{place}: {photo['archivo']}"
            assert photo["archivo"].startswith(f"{place}-"), where
            assert LICENSE.fullmatch(photo["licencia"]), f"{where}: {photo['licencia']}"
            file = PHOTOS / photo["archivo"]
            assert file.is_file(), where
            assert file.stat().st_size <= MAX_BYTES, where
            with Image.open(file) as image:
                assert image.format == "JPEG", where
                assert max(image.size) <= MAX_SIDE, where
                assert not dict(image.getexif()) and "exif" not in image.info, f"{where}: has EXIF"


def test_the_validator_says_what_is_wrong():
    good = entry("izamal")
    assert postales.validar({"izamal": good})["izamal"]["tipo"] is None
    assert postales.validar({"tixkokob": entry("tixkokob", town=True)})["tixkokob"]["historia"] == {"es": [], "en": []}

    def broken(change):
        item = copy.deepcopy(good)
        change(item)
        return item

    for change in (lambda x: x["fotos"].pop(), lambda x: x.pop("fuentes"), lambda x: x.update(fuentes=[]), lambda x: x.pop("historia"),
                   lambda x: x["nota"].pop("en"), lambda x: x["nota"].update(es="a" * 61), lambda x: x["fotos"][0]["titulo"].update(es="a" * 46),
                   lambda x: x["fotos"][0]["texto"].update(es="a" * 171), lambda x: x["fotos"][0].update(archivo="../x.jpg"),
                   lambda x: x["historia"]["es"].pop(), lambda x: x["historia"].update(es=["a" * 421, "b"]), lambda x: x.update(tipo="otro"),
                   lambda x: x["fotos"][0].update(liga="javascript:alert(1)")):
        with pytest.raises(postales.PostcardError):
            postales.validar({"izamal": broken(change)})
    town = entry("tixkokob", town=True)
    town["fotos"][0]["texto"]["es"] = "a" * 220
    postales.validar({"tixkokob": town})
    town["fotos"][0]["texto"]["es"] += "a"
    with pytest.raises(postales.PostcardError):
        postales.validar({"tixkokob": town})


def test_a_missing_file_or_place_means_no_postcard(tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["izamal"], towns=["tixkokob"])
    assert postales.tiene("yucatan_orden", "yu_izamal") and postales.tiene("yucatan_orden", "yu_izamal__caminata")
    assert not postales.tiene("yucatan_orden", "yu_progreso")
    assert not postales.tiene("holanda_orden", "yu_izamal") and not postales.tiene("yucatan", "merida_izamal")
    assert postales.cargar("holanda_orden") == {} and postales.de("yucatan_orden", "nowhere") is None
    missing = postales.faltan("yucatan_orden")
    assert "progreso" in missing and "izamal" not in missing and "tixkokob" not in missing
    assert len(postales.faltan("holanda_orden")) == len(postales.fines("holanda_orden")) + len(postales.pueblos("holanda_orden"))


def test_a_bad_entry_or_file_breaks_nothing(tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["izamal"])
    data = yaml.safe_load((tmp_path / "yucatan_orden.yaml").read_text(encoding="utf-8"))
    data["progreso"] = {"nota": "?"}
    (tmp_path / "yucatan_orden.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    postales.olvidar()
    assert set(postales.cargar("yucatan_orden")) == {"izamal"}
    (tmp_path / "yucatan_orden.yaml").write_text("[: not yaml", encoding="utf-8")
    postales.olvidar()
    assert postales.cargar("yucatan_orden") == {}


def test_the_photo_route_serves_only_the_names_of_a_yaml(web_ctx, tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["izamal"])
    (tmp_path / "postales").mkdir()
    (tmp_path / "postales" / "izamal-1.jpg").write_bytes(jpeg())
    (tmp_path / "postales" / "loose.jpg").write_bytes(jpeg())
    monkeypatch.setattr(sitio, "SITE", tmp_path)
    client = web_ctx.cliente()   # no session: photos are public, like the drawings
    response = client.get("/postales/izamal-1.jpg")
    assert response.status_code == 200 and response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    for url in ("/postales/loose.jpg", "/postales/izamal-2.jpg", "/postales/..%2Fyucatan_orden.yaml", "/postales/%2e%2e"):
        assert client.get(url).status_code == 404, url
