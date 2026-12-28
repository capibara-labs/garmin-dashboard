"""Postcards of the ordered trips (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 4): `viaje/postales/<trip>.yaml`, one entry per PLACE id (`izamal`, not
the stage id). A place with a stamp has three photos and a story; a town (`tipo: pueblo`) has one photo. A missing file or place only means there
is no postcard for it; a badly written entry is logged and left out (`validar` is what raises, the content tests call it)."""
import logging
import re
from pathlib import Path

import yaml

from viaje import ID_LUGAR, SUFIJO_CAMINATA, orden

log = logging.getLogger(__name__)
FOLDER = Path(__file__).parent
TOWN = "pueblo"
NOTE_MAX, TITLE_MAX, TEXT_MAX, TOWN_TEXT_MAX, STORY_MAX = 60, 45, 170, 220, 420
PHOTOS, TOWN_PHOTOS = 3, 1
PHOTO_NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}\.jpg")


class PostcardError(ValueError):
    """An entry of a postcards yaml is badly formed."""


def _text(value, where: str, limit: int | None = None) -> dict:
    if not isinstance(value, dict) or any(not isinstance(value.get(code), str) or not value[code].strip() for code in orden.LANGUAGES):
        raise PostcardError(f"{where}: needs a non-empty text in {' and '.join(orden.LANGUAGES)}")
    out = {code: value[code].strip() for code in orden.LANGUAGES}
    if limit is not None and any(len(text) > limit for text in out.values()):
        raise PostcardError(f"{where}: longer than {limit} characters")
    return out


def _string(value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PostcardError(f"{where}: needs a text")
    return value.strip()


def _link(value, where: str) -> str:
    link = _string(value, where)
    if not link.startswith(("https://", "http://")):
        raise PostcardError(f"{where}: {link!r} is not a link")
    return link


def _photo(raw, where: str, text_max: int) -> dict:
    if not isinstance(raw, dict):
        raise PostcardError(f"{where}: a photo is a mapping")
    name = _string(raw.get("archivo"), f"{where}.archivo")
    if not PHOTO_NAME.fullmatch(name):
        raise PostcardError(f"{where}: {name!r} is not a photo file name (lowercase, .jpg)")
    cut = raw.get("recortada", False)
    if not isinstance(cut, bool):
        raise PostcardError(f"{where}: recortada is true or false")
    return {"archivo": name, "titulo": _text(raw.get("titulo"), f"{where}.titulo", TITLE_MAX), "texto": _text(raw.get("texto"), f"{where}.texto", text_max),
            "alt": _text(raw.get("alt"), f"{where}.alt"), "autor": _string(raw.get("autor"), f"{where}.autor"),
            "licencia": _string(raw.get("licencia"), f"{where}.licencia"), "liga": _link(raw.get("liga"), f"{where}.liga"), "recortada": cut}


def _story(raw, where: str) -> dict:
    if not isinstance(raw, dict):
        raise PostcardError(f"{where}: a list of paragraphs per language")
    out = {}
    for code in orden.LANGUAGES:
        paragraphs = raw.get(code)
        if not isinstance(paragraphs, list) or not 2 <= len(paragraphs) <= 3:
            raise PostcardError(f"{where}.{code}: 2 or 3 paragraphs")
        out[code] = [_string(p, f"{where}.{code}") for p in paragraphs]
        if any(len(p) > STORY_MAX for p in out[code]):
            raise PostcardError(f"{where}.{code}: a paragraph is longer than {STORY_MAX} characters")
    if len(out["es"]) != len(out["en"]):
        raise PostcardError(f"{where}: both languages need the same paragraphs")
    return out


def validar_lugar(raw, where: str) -> dict:
    """One entry ready to use: {tipo: None|"pueblo", nota, fotos, historia: {es, en} (empty lists for a town), fuentes}."""
    if not isinstance(raw, dict):
        raise PostcardError(f"{where}: a place is a mapping")
    kind = raw.get("tipo")
    if kind not in (None, TOWN):
        raise PostcardError(f"{where}: tipo is {TOWN!r} or absent")
    town = kind == TOWN
    count = TOWN_PHOTOS if town else PHOTOS
    photos = raw.get("fotos")
    if not isinstance(photos, list) or len(photos) != count:
        raise PostcardError(f"{where}: exactly {count} photo(s)")
    if town and raw.get("historia") is not None:
        raise PostcardError(f"{where}: a town has no story")
    sources = raw.get("fuentes")
    if not isinstance(sources, list) or not sources:
        raise PostcardError(f"{where}: needs at least one source")
    return {"tipo": kind, "nota": _text(raw.get("nota"), f"{where}.nota", NOTE_MAX),
            "fotos": [_photo(p, f"{where}.fotos[{i}]", TOWN_TEXT_MAX if town else TEXT_MAX) for i, p in enumerate(photos)],
            "historia": {code: [] for code in orden.LANGUAGES} if town else _story(raw.get("historia"), f"{where}.historia"),
            "fuentes": [_link(s, f"{where}.fuentes") for s in sources]}


def validar(raw) -> dict:
    """The whole file ready to use ({place id: entry}); raises `PostcardError`."""
    if not isinstance(raw, dict) or not raw:
        raise PostcardError("the file is a mapping of place id to postcard")
    out = {}
    for place, entry in raw.items():
        if not isinstance(place, str) or not ID_LUGAR.fullmatch(place):
            raise PostcardError(f"{place!r} is not a place id")
        out[place] = validar_lugar(entry, place)
    return out


_CACHE: dict = {}


def cargar(pais: str) -> dict:
    """{place id: postcard} of an ordered trip, read once per process; {} without a file (or for any other zone). Never raises."""
    if pais not in orden.TRIPS:
        return {}
    if pais not in _CACHE:
        entries = {}
        try:
            path = FOLDER / f"{pais}.yaml"
            raw = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.is_file() else {}
            for place, entry in raw.items():
                try:
                    entries.update(validar({place: entry}))
                except PostcardError:
                    log.exception("postcards of %s: entry left out", pais)
        except Exception:   # noqa: BLE001 - a broken file means no postcards, never a broken screen
            log.exception("postcards of %s: the file cannot be read", pais)
        _CACHE[pais] = entries
    return _CACHE[pais]


def de(pais: str, lugar: str) -> dict | None:
    """The postcard of a place of a trip, or None."""
    return cargar(pais).get(lugar)


def de_pueblo(pais: str, lugar: str) -> dict | None:
    """The postcard of a town (never of the end of a stage: that one belongs to its stamp), or None."""
    return de(pais, lugar) if pais in orden.TRIPS and lugar not in fines(pais) else None


def fines(pais: str) -> list[str]:
    """The places with a stamp of a trip (the end of each stage), in trip order; [] for any other zone."""
    return [s["towns"][-1]["id"] for s in orden.load(pais)["stages"]] if pais in orden.TRIPS else []


def pueblos(pais: str) -> list[dict]:
    """The towns of a trip ({id, name, name_en, drawing...}), in trip order, never the end of a stage."""
    if pais not in orden.TRIPS:
        return []
    ends = set(fines(pais))
    return [t for s in orden.load(pais)["stages"] for t in s["towns"] if t["id"] not in ends]


def lugar_de(pais: str, ruta_id: str) -> str | None:
    """The place a stage (either version of its route id) reaches, or None."""
    if pais not in orden.TRIPS:
        return None
    base = ruta_id.removesuffix(SUFIJO_CAMINATA)
    return next((s["towns"][-1]["id"] for s in orden.load(pais)["stages"] if s["id"] == base), None)


def tiene(pais: str, ruta_id: str) -> bool:
    """True when the stamp of that stage has a postcard."""
    return pais in orden.TRIPS and lugar_de(pais, ruta_id) in cargar(pais)


def faltan(pais: str) -> list[str]:
    """The places of a trip (stamps and towns) that still have no postcard."""
    have = cargar(pais)
    return [p for p in [*fines(pais), *(t["id"] for t in pueblos(pais))] if p not in have]


def archivos() -> frozenset[str]:
    """The photo file names some postcard uses: the only ones the web serves."""
    return frozenset(photo["archivo"] for pais in orden.TRIPS for entry in cargar(pais).values() for photo in entry["fotos"])


def olvidar() -> None:
    """Forgets what was read (tests that change `FOLDER`)."""
    _CACHE.clear()
