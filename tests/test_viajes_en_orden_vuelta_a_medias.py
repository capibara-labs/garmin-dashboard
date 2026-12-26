"""Simulation of the ordered trips (2026-12-26): somebody (or a group) who did every stage once and is half way through the second lap, leaves for
another trip and comes back with no stage chosen: the trip is where it was («cada uno se queda donde iba»), not at the first stage."""
from datetime import timedelta

import pytest
import sqlalchemy as sa

from viaje import orden
from web import viaje_etapas
from web.modelos import Sello, Viaje
from ayudas import csrf_de
from test_viaje_etapas import D0, EQUIPO, ZONA, correr, elegir, empezar, persona, sembrar_sello, viaje_de
from test_viaje_etapas_grupo import api as api_grupo, empezar as empezar_grupo, etapa as etapa_grupo, m  # noqa: F401  (m: the group fixture)

ORDEN = orden.stage_ids(ZONA)


def test_a_person_half_way_through_the_second_lap_comes_back_to_that_stage(web_ctx):
    uid, cl = persona(web_ctx)
    for sid in ORDEN:
        sembrar_sello(web_ctx, uid, sid)
    empezar(web_ctx, uid)   # everything done: the lap starts at the first stage
    with web_ctx.sesiones() as db:
        assert viaje_de(db, uid).ruta == ORDEN[0]
    r = elegir(cl, ORDEN[1])   # «Repetir» the second stage by hand and walk 5 km in it
    assert r.status_code == 200
    with web_ctx.sesiones() as db:
        correr(db, uid, D0, 5.0)
    assert elegir(cl, "", pais="camino_santiago").status_code == 200   # another trip
    r = elegir(cl, "")   # back to Baja California with no stage
    assert r.status_code == 200
    estado = r.json()["orden"]["viajes"][0]
    assert estado["ruta_actual"] == ORDEN[1]
    assert estado["etapas"][1]["km_hechos"] == pytest.approx(5.0, abs=0.1)


def test_a_group_half_way_through_the_second_lap_comes_back_to_that_stage(m, web_ctx):  # noqa: F811
    empezar_grupo(m)
    m.corre("Ana", 21, sum(EQUIPO[sid] for sid in ORDEN) + 5)   # the whole trip in one go, and 5 km of the second lap
    m.dia(21)
    assert api_grupo(m)["orden"]["viajes"][0]["completo"] is True
    assert m.elegir(ORDEN[1], pais=ZONA).status_code == 200   # «Repetir» the second stage by hand
    m.corre("Ana", 21, 8, clave="segunda-vuelta")
    assert m.elegir("cp_salas", pais="camino_santiago").status_code == 200
    assert m.elegir("", pais=ZONA).status_code == 200
    assert api_grupo(m)["orden"]["viajes"][0]["ruta_actual"] == ORDEN[1]
    assert etapa_grupo(m, ORDEN[1])["km_hechos"] == pytest.approx(8.0, abs=0.2)   # the 5 km of the lap just started stay saved in it (plan rule 4), plus the 8 here
