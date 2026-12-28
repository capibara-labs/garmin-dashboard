"""C1 (docs/PLAN_VIAJES_EN_ORDEN.md): the Camino de Santiago as an ordered trip: its data agrees with the zone it takes the place of, and its prizes."""
import pytest

import viaje
from dashboard import premios
from viaje import orden

ZONE = "camino_santiago"
OLD = viaje.cargar("camino_primitivo")
STAMP_PLACES = ["salas", "tineo", "pola_allande", "grandas", "lugo", "melide", "santiago", "fisterra"]


def _old_km():
    """{place id: km from Oviedo} in the old zone (its longest route passes through every place)."""
    longest = max(OLD["rutas"], key=lambda r: r["km"])
    return {p["id"]: p["km"] for p in longest["paradas"]}


def test_eight_stages_one_per_stamp_place_with_the_prefix():
    trip = orden.load(ZONE)
    assert [s["towns"][-1]["id"] for s in trip["stages"]] == STAMP_PLACES
    assert all(s["id"] == "cp_" + s["towns"][-1]["id"] for s in trip["stages"])
    assert trip["replaces"] == "camino_primitivo" and orden.replacement("camino_primitivo") == ZONE and orden.replacement("yucatan") == "yucatan_orden" and orden.replacement("camino_santiago") is None


def test_km_are_the_real_distance_of_the_old_zone_and_add_up_to_400():
    trip = orden.load(ZONE)
    old = _old_km()
    total = 0.0
    for stage in trip["stages"]:
        for town in stage["towns"]:
            assert total + town["km"] == pytest.approx(old[town["id"]]), town["id"]   # the same place at the same distance from Oviedo
        total += stage["km"]
    assert total == 400 == old["fisterra"]
    assert trip["start"]["id"] == OLD["inicio"]["id"]


def test_every_place_of_the_old_zone_is_in_the_new_trip_with_the_same_id():
    trip = orden.load(ZONE)
    new = {t["id"] for s in trip["stages"] for t in s["towns"]}
    assert new == set(_old_km())


def test_two_pieces_ending_at_lugo_and_fisterra():
    pieces = orden.pieces(ZONE)
    lengths = [sum(next(s["km"] for s in orden.load(ZONE)["stages"] if s["id"] == i) for i in ids) for ids in pieces]
    assert [ids[-1] for ids in pieces] == ["cp_lugo", "cp_fisterra"] and lengths == [212, 188]
    assert max(len(s["towns"]) for s in orden.load(ZONE)["stages"]) <= 4 and len(pieces[0]) + len(pieces[1]) == 8
    scenes = {s["id"]: s["scene"] for s in orden.load(ZONE)["stages"]}
    assert scenes["cp_lugo"] == "cp_lugo" and scenes["cp_salas"] == "salas"   # goals have their own scene id


def test_prizes_by_number_of_stamps_dances_1_3_5_pet_7_gold_with_all():
    table = premios.puntos_para(ZONE)
    assert [table[k] for k in ("baile1", "baile2", "baile3", "mascota")] == [1, 3, 5, 7]
    clothes = {k: n for k, n in table.items() if k in premios.ROPA}
    assert sorted(clothes.values()) == [2, 4, 6] and set(clothes) == set(premios.COSA_DE_ROPA[ZONE])
    assert premios.debidos(ZONE, 3) == ["baile1", "botas", "baile2"]
    stages = [s["towns"][-1]["id"] for s in orden.load(ZONE)["stages"]]
    assert premios.destinos(ZONE) == frozenset(stages) and not premios.sello_oro(ZONE, stages[:-1]) and premios.sello_oro(ZONE, stages)


def test_clothes_are_the_existing_ones_of_the_old_camino():
    cosas = viaje.vestuario(ZONE)["cosas"]
    old = viaje.vestuario("camino_primitivo")["cosas"]
    assert set(cosas) == set(premios.COSA_DE_ROPA[ZONE].values()) and set(cosas) <= set(old)


def test_with_the_switch_off_the_old_rules_are_the_same():
    assert premios.puntos_para("camino_primitivo") == {"baile1": 1, "baile2": 2, "baile3": 3, "mascota": 4}
