"""Y1 (docs/PLAN_VIAJES_EN_ORDEN.md): Yucatán and Holanda as ordered trips: their data agrees with the zones they take the place of, the km are the
agreed ones and split by the real way, the trips are circuits, the facts are never invented, and the prizes come by number of stamps."""
import math
import re
from pathlib import Path

import pytest
import yaml

import viaje
from dashboard import premios
from viaje import orden

ROOT = Path(__file__).resolve().parent.parent
TRIPS = {
    "yucatan_orden": {
        "old": "yucatan", "total": 900, "pieces": [300, 310, 290], "goals": ["yu_chichen_itza", "yu_bacalar", "yu_merida"], "prefix": "yu_",
        "stamps": ["progreso", "izamal", "chichen_itza", "holbox", "cancun", "playa_del_carmen", "bacalar", "campeche", "merida"],
        "new": ["chicxulub", "ek_balam", "holbox", "playa_del_carmen", "calakmul", "celestun"],
        "new_facts": {"holbox", "playa_del_carmen"},   # the stamp places that did not exist in the old zone: their fact cites Wikipedia in the yaml header
        "clothes": {"lentes": "lentes_sol", "guayabera": "guayabera", "sombrero": "sombrero_playa", "paliacate": "paliacate"}},
    "holanda_orden": {
        "old": "holanda", "total": 1200, "pieces": [290, 310, 320, 280], "goals": ["ho_maastricht", "ho_giethoorn", "ho_amsterdam", "ho_la_haya"], "prefix": "ho_",
        "stamps": ["kinderdijk", "maastricht", "utrecht", "giethoorn", "groninga", "texel", "amsterdam", "keukenhof", "la_haya"],
        "new": ["breda", "nimega", "texel", "zaanse_schans", "zandvoort", "scheveningen"],
        "new_facts": {"texel"},
        "clothes": {"zuecos": "zuecos", "bufanda": "bufanda_delft", "gorra": "gorra_tulipan", "playera": "playera_rayas"}},
}
ZONES = list(TRIPS)


def _old(zone):
    return viaje.cargar(TRIPS[zone]["old"])


def _places(trip):
    return [t for s in trip["stages"] for t in s["towns"]]


def _haversine(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _texts(path):
    """Every string of a yaml file: where the old facts live."""
    out = set()

    def walk(x):
        if isinstance(x, str):
            out.add(x.strip())
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(yaml.safe_load(path.read_text(encoding="utf-8")))
    return out


@pytest.mark.parametrize("zone", ZONES)
def test_nine_stamp_stages_with_the_prefix_and_the_agreed_pieces(zone):
    spec, trip = TRIPS[zone], orden.load(zone)
    assert [s["towns"][-1]["id"] for s in trip["stages"]] == spec["stamps"]
    assert all(s["id"] == spec["prefix"] + s["towns"][-1]["id"] for s in trip["stages"]) and len(trip["stages"]) == 9
    assert all(len(s["id"] + viaje.SUFIJO_CAMINATA) <= 30 and len(s["id"]) <= 20 for s in trip["stages"])
    assert trip["replaces"] == spec["old"] and orden.replacement(spec["old"]) == zone
    pieces = orden.pieces(zone)
    assert [ids[-1] for ids in pieces] == spec["goals"]
    assert [sum(next(s["km"] for s in trip["stages"] if s["id"] == i) for i in ids) for ids in pieces] == spec["pieces"]
    assert sum(s["km"] for s in trip["stages"]) == spec["total"] and all(s["km"] == int(s["km"]) for s in trip["stages"])
    assert max(len(s["towns"]) for s in trip["stages"]) <= 4 and all(len([t for s in trip["stages"] if s["id"] in ids for t in s["towns"]]) <= 8
                                                                       for ids in pieces)   # at most 8 places a piece
    assert all(s["scene"] == s["id"] for s in trip["stages"] if s["id"] in spec["goals"])   # every goal has its own arrival scene id


@pytest.mark.parametrize("zone", ZONES)
def test_the_trip_is_a_circuit_and_old_places_keep_their_id_position_and_drawing(zone):
    trip, old = orden.load(zone), _old(zone)
    assert trip["start"]["id"] == old["inicio"]["id"] and trip["stages"][-1]["towns"][-1]["id"] == trip["start"]["id"]   # ends where it starts
    assert (trip["stages"][-1]["towns"][-1]["lon"], trip["stages"][-1]["towns"][-1]["lat"]) == (trip["start"]["lon"], trip["start"]["lat"])
    assert trip["stages"][0]["start"] == trip["start"] and trip["stages"][1]["start"] == trip["stages"][0]["towns"][-1]
    before = {p["id"]: p for r in old["rutas"] for p in r["paradas"]}
    new = {t["id"]: t for t in _places(trip)}
    assert set(before) <= set(new) | {trip["start"]["id"]}   # nothing of the old zone is lost
    for place_id, place in before.items():
        if place_id != trip["start"]["id"]:
            assert (new[place_id]["lon"], new[place_id]["lat"], new[place_id]["name"]) == (place["lon"], place["lat"], place["nombre"]), place_id
    assert set(new) - set(before) - {trip["start"]["id"]} == set(TRIPS[zone]["new"])


@pytest.mark.parametrize("zone", ZONES)
def test_km_inside_each_piece_follow_the_real_way_between_places(zone):
    trip = orden.load(zone)
    for ids in orden.pieces(zone):
        stages = [s for s in trip["stages"] if s["id"] in ids]
        chain = [stages[0]["start"]] + [t for s in stages for t in s["towns"]]
        legs = [_haversine(a, b) * 1.3 for a, b in zip(chain, chain[1:])]
        total = sum(s["km"] for s in stages)
        kms, passed = [], 0.0
        for s in stages:   # the km of each leg: the difference between consecutive towns
            before = 0.0
            for t in s["towns"]:
                kms.append(t["km"] - before)
                before = t["km"]
            passed += s["km"]
        assert len(kms) == len(legs) and sum(kms) == total
        for leg, km in zip(legs, kms):
            assert km >= 1 and abs(km - leg / sum(legs) * total) < 1.0 + 1e-9, (leg, km)   # whole numbers, largest remainder: within 1 km of exact


@pytest.mark.parametrize("zone", ZONES)
def test_every_fact_comes_from_the_old_yaml_or_is_cited(zone):
    spec = TRIPS[zone]
    old_texts = _texts(ROOT / "viaje" / f"{spec['old']}.yaml") | _texts(ROOT / "viaje" / "vestuario" / f"{spec['old']}.yaml")
    header = "\n".join(line for line in (ROOT / "viaje" / "orden" / f"{zone}.yaml").read_text(encoding="utf-8").splitlines() if line.startswith("#"))
    for stage in orden.load(zone)["stages"]:
        place = stage["towns"][-1]["id"]
        if place in spec["new_facts"]:
            assert "https://en.wikipedia.org/wiki/" in header and stage["name"]["en"].split()[0] in header   # cited public source, named in the header
        else:
            for language in ("es", "en"):   # a whole old text or a sentence of one (the wardrobe facts have a joke after the fact)
                assert any(stage["fact"][language].rstrip(".") in text for text in old_texts), (stage["id"], language)   # never invented
    for place_id in spec["new"]:   # every new place cites its coordinates
        name = next(t["name_en"] for t in _places(orden.load(zone)) if t["id"] == place_id)
        assert re.search(re.escape(name.split()[0]), header), place_id
    assert "estimat" in header.lower() and "x 1.3" in header   # the km are said to be estimates, and how they were split


@pytest.mark.parametrize("zone", ZONES)
def test_prizes_by_number_of_stamps_dances_1_3_5_pet_7_gold_with_all_nine(zone):
    spec = TRIPS[zone]
    table = premios.puntos_para(zone)
    assert [table[k] for k in ("baile1", "baile2", "baile3", "mascota")] == [1, 3, 5, 7]
    clothes = {k: n for k, n in table.items() if k in premios.ROPA}
    assert sorted(clothes.values()) == [2, 4, 6, 8] and premios.COSA_DE_ROPA[zone] == spec["clothes"]
    assert premios.debidos(zone, 4) == [k for k, n in table.items() if n <= 4] and len(premios.debidos(zone, 8)) == 8
    stages = [s["towns"][-1]["id"] for s in orden.load(zone)["stages"]]
    assert premios.destinos(zone) == frozenset(stages) and not premios.sello_oro(zone, stages[:-1]) and premios.sello_oro(zone, stages)
    assert premios.MASCOTAS[zone] == premios.MASCOTAS[spec["old"]]   # the pets of the old zone
    assert premios.puntos_para(spec["old"]) == {"baile1": 1, "baile2": 2, "baile3": 3, "mascota": 4}   # switch off: today's rules


@pytest.mark.parametrize("zone", ZONES)
def test_clothes_are_the_existing_ones_of_the_old_zone(zone):
    cosas = viaje.vestuario(zone)["cosas"]
    old = viaje.vestuario(TRIPS[zone]["old"])["cosas"]
    assert set(cosas) == set(TRIPS[zone]["clothes"].values()) and set(cosas) <= set(old)
    assert {(c, x["ranura"]) for c, x in cosas.items()} <= {(c, x["ranura"]) for c, x in old.items()}   # the same slot as before
    assert len({x["ranura"] for x in cosas.values()}) == 4   # four different slots: they all show at once


def test_the_white_list_of_prize_keys_covers_every_trip_and_clothing_key():
    from dashboard import validar
    assert set(validar.ZONAS_PREMIO) >= {*viaje.PAISES, *orden.TRIPS}
    assert set(validar.CLAVES_ROPA.split("|")) == set(premios.ROPA)


# ---- What the old routes already did ----
def test_yucatan_backfill_stages_by_the_last_stop_and_the_places_passed():
    f = lambda *reached: orden.backfill_stages("yucatan_orden", set(reached))   # noqa: E731
    assert f("progreso", "izamal") == ["yu_progreso", "yu_izamal"] and f("chichen_itza") == ["yu_chichen_itza"]
    assert f("cancun") == ["yu_holbox", "yu_cancun"]   # Holbox has no old route: it comes with Cancún
    assert f("bacalar") == ["yu_playa_del_carmen", "yu_bacalar"]   # and Playa del Carmen with Bacalar
    assert f("campeche") == ["yu_campeche"] and f("merida") == ["yu_merida"]
    assert f("progreso", "cancun", "bacalar", "campeche", "chichen_itza", "merida") == [
        "yu_progreso", "yu_chichen_itza", "yu_holbox", "yu_cancun", "yu_playa_del_carmen", "yu_bacalar", "yu_campeche", "yu_merida"]   # the old loop route
    assert f() == [] and f("narnia") == []


def test_holanda_backfill_stages_by_the_last_stop_and_the_places_passed():
    f = lambda *reached: orden.backfill_stages("holanda_orden", set(reached))   # noqa: E731
    assert f("kinderdijk") == ["ho_kinderdijk"] and f("maastricht") == ["ho_maastricht"] and f("keukenhof") == ["ho_keukenhof"]
    assert f("giethoorn") == ["ho_utrecht", "ho_giethoorn"]   # Utrecht has no old route: it comes with Giethoorn
    assert f("utrecht") == ["ho_utrecht"]   # passing through it on an old route is enough
    assert f("amsterdam") == ["ho_texel", "ho_amsterdam"] and f("groninga") == ["ho_groninga"] and f("la_haya") == ["ho_la_haya"]


@pytest.mark.parametrize("zone", ZONES)
def test_the_old_routes_are_matched_by_their_last_stop(zone):
    ends = orden.old_route_ends(zone)
    assert set(ends) == {r["id"] for r in _old(zone)["rutas"]}
    assert set(ends.values()) <= {t["id"] for t in _places(orden.load(zone))} | {orden.load(zone)["start"]["id"]}
    stamps = {s["towns"][-1]["id"] for s in orden.load(zone)["stages"]}
    assert set(ends.values()) <= stamps   # every old destination is a stamp place of the new trip
    assert len(stamps - set(ends.values())) == 2   # two new stamp places per trip (Holbox and Playa del Carmen; Utrecht and Texel)
