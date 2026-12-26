"""Findings of the usage simulation of the ordered trips (2026-12-26): #2 repeating a stage keeps the km of the stage under way."""
import pytest

from viaje import orden
from test_viaje_etapas import D0, ZONA, correr, elegir, persona, terminar
from test_viaje_etapas_grupo import api as api_grupo, empezar as empezar_grupo, etapa as etapa_grupo, m  # noqa: F401

ORDEN = orden.stage_ids(ZONA)


def test_repeating_a_done_stage_right_after_an_arrival_keeps_the_km_of_the_stage_under_way(web_ctx):
    uid, cl = persona(web_ctx)
    assert elegir(cl, "").status_code == 200
    terminar(web_ctx, uid, D0)   # arrival at stage 1: stage 2 starts by itself (auto)
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 5.0)
    r = elegir(cl, ORDEN[0])   # «Repetir» the stage just done, the same day as the arrival
    assert r.status_code == 200
    viajes = r.json()["orden"]["viajes"][0]
    assert viajes["ruta_actual"] == ORDEN[0] and viajes["etapas"][1]["km_hechos"] == pytest.approx(5.0, abs=0.1)
    assert viajes["etapas"][0]["km_hechos"] == pytest.approx(0.0, abs=0.1)
    back = elegir(cl, ORDEN[1]).json()["orden"]["viajes"][0]
    assert back["ruta_actual"] == ORDEN[1] and back["etapas"][1]["km_hechos"] == pytest.approx(5.0, abs=0.1)


def test_a_group_repeating_a_done_stage_right_after_an_arrival_keeps_the_km_of_the_stage_under_way(m):  # noqa: F811
    empezar_grupo(m)
    m.corre("Ana", 21, 109.5)   # the team stage 1 (109 km) is done
    m.dia(21)
    m.corre("Ana", 21, 20, clave="extra")
    m.dia(21)
    assert api_grupo(m)["orden"]["viajes"][0]["ruta_actual"] == ORDEN[1]
    assert m.elegir(ORDEN[0], pais=ZONA).status_code == 200   # «Repetir»
    assert etapa_grupo(m, ORDEN[1])["km_hechos"] == pytest.approx(20.0, abs=0.2)
    assert m.elegir(ORDEN[1], pais=ZONA).status_code == 200
    assert etapa_grupo(m, ORDEN[1])["km_hechos"] == pytest.approx(20.0, abs=0.2)
