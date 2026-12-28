"""Prizes by number of stamps (dances 1/3/5, pet 7, clothes between, gold with every destination) in a group on a new trip, with a member who pauses and
one who leaves and comes back: each one has the stamps of the stages they ran in while in the group, and their prizes follow that count."""
from datetime import date

import pytest
import sqlalchemy as sa

from test_viajes_en_orden_grupo_flujo import premios_de, revisar_todos
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture of that file
from ayudas import post_grupos
from test_web_viaje_grupo import liga
from web.modelos import Sello

pytestmark = pytest.mark.para_todos

ZONA = "yucatan_orden"
NOMBRES = ("Ana", "Beto", "Carla", "Dani")


def _etapa_en_curso(m):
    t = next(x for x in m.ver("Ana").json()["orden"]["viajes"] if x["activo"])
    return next(e for e in t["etapas"] if e["id"] == t["ruta_actual"])


def _terminar_etapa(m, quienes, dia):
    """The listed members run what is missing of the stage under way (a bit more); the others do not run."""
    etapa = _etapa_en_curso(m)
    for q in quienes:
        m.corre(q, dia, etapa["faltan"] / len(quienes) + 0.3)
    m.dia(dia)
    revisar_todos(m, date(2026, 11, dia))
    revisar_todos(m, date(2026, 11, dia))
    return etapa["id"]


def _sellos(m):
    with m.ctx.sesiones() as db:
        por = {n: sorted(s.ruta for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == m.ids[n], Sello.pais == ZONA))) for n in NOMBRES}
    return por


def _claves(m, nombre):
    return sorted(c for u, c in premios_de(m, ZONA) if u == m.ids[nombre])


def test_stamps_and_prizes_of_a_group_with_a_paused_member_and_one_who_left_and_came_back(web_ctx):
    m = Mundo(web_ctx, nombres=NOMBRES)
    assert m.elegir("", pais=ZONA).status_code == 200
    primera = _terminar_etapa(m, NOMBRES, 21)   # everybody
    assert all(s == [primera] for s in _sellos(m).values())
    assert all(_claves(m, n) == ["baile1"] for n in NOMBRES)   # one stamp: the first dance
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="1")
    segunda = _terminar_etapa(m, ("Ana", "Beto", "Dani"), 22)   # Carla is paused: her days stay hidden
    m.post("Carla", f"/grupos/{m.gid}/pausar", pausado="0")
    m.post("Dani", f"/grupos/{m.gid}/salir")
    tercera = _terminar_etapa(m, ("Ana", "Beto", "Carla"), 23)   # Dani is out
    assert post_grupos(m.cl["Dani"], f"/grupos/unirse/{liga(m.cl['Ana'], m.gid)}").status_code == 303   # Dani comes back with a new invitation
    cuarta = _terminar_etapa(m, NOMBRES, 24)
    sellos = _sellos(m)
    assert sellos["Ana"] == sorted([primera, segunda, tercera, cuarta]) and sellos["Beto"] == sellos["Ana"]
    assert sellos["Carla"] == sorted([primera, segunda, tercera, cuarta])   # paused but she went out in the last month: pausing is still being in the group
    assert sellos["Dani"] == sorted([primera, segunda, cuarta])   # not the one he was out in; what he did before leaving stays
    por_sellos = {"baile1": 1, "lentes": 2, "baile2": 3, "guayabera": 4}
    for nombre, hechos in (("Ana", 4), ("Beto", 4), ("Carla", 4), ("Dani", 3)):
        assert _claves(m, nombre) == sorted(c for c, n in por_sellos.items() if n <= hechos), (nombre, _claves(m, nombre))
    assert not any(c in ("baile3", "mascota", "oro") for _, c in premios_de(m, ZONA))   # five, seven and every destination are far
