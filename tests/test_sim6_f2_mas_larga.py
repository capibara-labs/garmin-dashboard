"""Sim6 F2 item 3: «Tu más larga»: the run (or walk, separately) of today is the longest ever and there were at least 3 before (`hoy.mas_larga`)."""
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ayudas import CONFIG_FIXTURE, fixture
from dashboard import build
from test_build import _act

ROOT = Path(__file__).parent.parent
PLAN = ROOT / "plan" / "plan.example.json"


def salida(dia_hoy: str, actividades: list, config=CONFIG_FIXTURE):
    hoy = date.fromisoformat(dia_hoy)
    return build.build({**fixture(), "activities": actividades}, build.load(PLAN), config,
                       datetime(hoy.year, hoy.month, hoy.day, 20, 0, tzinfo=ZoneInfo("America/Merida")))


def act(i: int, dia: str, km: float, tipo="running"):
    return _act(i, dia, tipo, minutos=40, distance=km * 1000.0)


PREVIAS = [act(1, "2026-11-10", 5.0), act(2, "2026-11-14", 7.9), act(3, "2026-11-20", 6.0)]


def test_longest_run_ever_with_three_before_is_told():
    out = salida("2026-12-02", [*PREVIAS, act(9, "2026-12-02", 8.2)])
    assert out["hoy"]["mas_larga"] == [{"tipo": "corrida", "km": 8.2}]


def test_needs_three_before_and_to_beat_all_of_them():
    assert "mas_larga" not in salida("2026-12-02", [*PREVIAS[:2], act(9, "2026-12-02", 8.2)])["hoy"]
    assert "mas_larga" not in salida("2026-12-02", [*PREVIAS, act(9, "2026-12-02", 7.9)])["hoy"]
    assert "mas_larga" not in salida("2026-12-02", [*PREVIAS, act(9, "2026-12-01", 8.2)])["hoy"]   # yesterday's is not «just logged»


def test_walks_are_told_apart_from_runs():
    caminatas = [act(20 + n, f"2026-11-{10 + n:02d}", 2.0 + n, "walking") for n in range(3)]
    out = salida("2026-12-02", [*PREVIAS, *caminatas, act(9, "2026-12-02", 3.0), act(10, "2026-12-02", 9.5, "walking")])
    assert out["hoy"]["mas_larga"] == [{"tipo": "caminata", "km": 9.5}]   # the 3 km run is not a record: the walk is, separately


def test_the_week_card_marks_the_record_with_one_run_too():
    lunes = salida("2026-11-30", [*PREVIAS[:2], act(3, "2026-11-12", 6.0), act(9, "2026-11-25", 8.2)])
    assert lunes["hoy"]["tu_semana"]["destacado"] == {"tipo": "larga", "km": 8.2, "record": True}
    sin_record = salida("2026-11-30", [*PREVIAS, act(9, "2026-11-25", 7.0), act(10, "2026-11-26", 6.5)])
    assert sin_record["hoy"]["tu_semana"]["destacado"] == {"tipo": "larga", "km": 7.0}


def largas(out):
    return [x for x in out["celebraciones"]["hoy"] if x["tipo"] == "larga"]


def test_the_longest_run_has_its_own_celebration_with_what_it_beat():
    out = salida("2026-12-02", [*PREVIAS, act(9, "2026-12-02", 8.2)])
    assert largas(out) == [{"id": "larga:corrida:2026-12-02", "tipo": "larga", "fecha": "2026-12-02", "clase": "corrida", "km": 8.2, "antes_km": 7.9}]
    assert all("mas_larga" not in x for x in out["celebraciones"]["hoy"])   # the session does not repeat it
    ayer = salida("2026-12-02", [*PREVIAS, act(9, "2026-12-01", 8.2)])
    assert [x["id"] for x in largas(ayer)] == ["larga:corrida:2026-12-01"]
    assert largas(salida("2026-12-03", [*PREVIAS, act(9, "2026-12-01", 8.2)])) == []
    dos = salida("2026-12-02", [*PREVIAS, act(8, "2026-12-01", 8.2), act(9, "2026-12-02", 9.0)])
    assert [(x["km"], x["antes_km"]) for x in largas(dos)] == [(9.0, 8.2)]   # yesterday's was beaten today: one only


def test_walks_and_runs_are_celebrated_apart_and_few_or_equal_ones_are_not():
    caminatas = [act(20 + n, f"2026-11-{10 + n:02d}", 2.0 + n, "walking") for n in range(3)]
    out = salida("2026-12-02", [*PREVIAS, *caminatas, act(10, "2026-12-02", 9.5, "walking")])
    assert [(x["clase"], x["km"], x["antes_km"]) for x in largas(out)] == [("caminata", 9.5, 4.0)]
    assert largas(salida("2026-12-02", [*PREVIAS[:2], act(9, "2026-12-02", 8.2)])) == []
    assert largas(salida("2026-12-02", [*PREVIAS, act(9, "2026-12-02", 7.9)])) == []


def test_an_old_longer_run_of_the_history_is_not_forgotten():
    from dashboard.metricas import larga
    vieja = {"startTimeLocal": "2025-05-01 07:00:00", "distance": 21000.0}
    data = {"activities": [*PREVIAS, act(9, "2026-12-02", 8.2)]}
    assert larga.recientes(date(2026, 12, 2), data, CONFIG_FIXTURE) and not larga.recientes(date(2026, 12, 2), data, CONFIG_FIXTURE, [vieja, *data["activities"]])


def test_without_a_plan_it_comes_out_and_runs_with_no_splits_only_have_the_longest():
    """Runs from a phone carry no `fastestSplit_*`: no time record is celebrated and the records section shows only the longest one."""
    sin_plan = {**CONFIG_FIXTURE, "sin_plan": True}
    acts = [{k: v for k, v in a.items() if not k.startswith("fastestSplit_")} for a in [*PREVIAS, act(9, "2026-12-02", 8.2)]]
    out = build.build({**fixture(), "activities": acts, "historial_corridas": []}, build.load(PLAN), sin_plan,
                      datetime(2026, 12, 2, 20, 0, tzinfo=ZoneInfo("America/Merida")))
    assert [x["tipo"] for x in out["celebraciones"]["hoy"]] == ["larga"]
    assert [m["clave"] for m in out["mejores_marcas"]] == ["larga"]
