"""A small postcards folder of the tests' own, so they never depend on the real content."""
import copy
import io

import yaml
from PIL import Image

from viaje import orden, postales

PHOTO = {"titulo": {"es": "Título", "en": "Title"}, "texto": {"es": "Texto corto.", "en": "Short text."}, "alt": {"es": "Foto", "en": "Photo"},
         "autor": "Alguien", "licencia": "CC BY 2.0", "liga": "https://commons.wikimedia.org/wiki/File:X.jpg"}


def entry(place: str, town: bool = False) -> dict:
    out = {"nota": {"es": f"Nota de {place}.", "en": f"Note of {place}."},
           "fotos": [{"archivo": f"{place}-{n}.jpg", **copy.deepcopy(PHOTO)} for n in range(1, 2 if town else 4)], "fuentes": ["https://example.org/x"]}
    if town:
        out["tipo"] = "pueblo"
    else:
        out["historia"] = {"es": ["Uno.", "Dos."], "en": ["One.", "Two."]}
    return out


def content(tmp_path, monkeypatch, stamps=(), towns=(), zone: str = "yucatan_orden") -> None:
    """Writes the yaml of `zone` with those places in a folder of its own and makes the loader read it."""
    assert zone in orden.TRIPS
    data = {p: entry(p) for p in stamps} | {p: entry(p, town=True) for p in towns}
    (tmp_path / f"{zone}.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(postales, "FOLDER", tmp_path)
    monkeypatch.setattr(postales, "_CACHE", {})


def jpeg(width: int = 8, height: int = 8) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(out, "JPEG")
    return out.getvalue()
