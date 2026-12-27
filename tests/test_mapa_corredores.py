"""The people on the new big map (site/mapa_grande.js): who runs, the advance with new km and where they stand when they stop."""
import sqlalchemy as sa

from test_web_viaje_grupo import Mundo
from web import diseno_grupos, viajes_en_orden
from web.modelos import Bloqueo, MiembroGrupo


def grupo_en_orden(web_ctx, km, zona="yucatan_orden"):
    m = Mundo(web_ctx, nombres=tuple(km))
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert m.elegir("", pais=zona).status_code == 200
    m.dia(21)
    for quien, n in km.items():
        if n:
            m.corre(quien, 21, n)
    return m


def viaje_activo(m, quien="Ana"):
    return next(x for x in m.ver(quien).json()["orden"]["viajes"] if x["activo"])


KM = {"Ana": 0, "Beto": 9.0, "Carla": 3.0, "Dani": 12.0, "Eli": 5.0}


def test_the_stage_under_way_brings_who_runs_you_and_the_two_with_most_km(web_ctx):
    m = grupo_en_orden(web_ctx, KM)
    peloton = viaje_activo(m)["peloton"]
    en_mapa = [q for q in peloton["corredores"] if q["mapa"]]
    assert len(en_mapa) == 3 and peloton["mas_mapa"] == 2
    assert sum(q["yo"] for q in en_mapa) == 1   # the one who looks, with 0 km too
    with web_ctx.sesiones() as db:
        diseno_grupos.poner(db, m.ids["Ana"], True)
    colores = {p["nombre"].split()[0]: p["color"] for p in m.ver("Ana").json()["aporte"]["personas"]}
    assert {q["color"] for q in en_mapa} == {colores[n] for n in ("Ana", "Beto", "Dani")}   # the same colours as the bar
    assert [q["yo"] for q in viaje_activo(m, "Dani")["peloton"]["corredores"] if q["mapa"]].count(True) == 1


def test_paused_and_blocked_people_do_not_run_and_a_trip_not_under_way_has_nobody(web_ctx):
    m = grupo_en_orden(web_ctx, KM)
    with web_ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Dani"]).values(pausado=True))
        db.add(Bloqueo(bloqueador_id=m.ids["Ana"], bloqueado_id=m.ids["Beto"]))
        db.commit()
    peloton = viaje_activo(m)["peloton"]
    assert len(peloton["corredores"]) == 3 and peloton["mas_mapa"] == 0   # Ana, Carla and Eli
    otros = [x for x in m.ver("Ana").json()["orden"]["viajes"] if not x["activo"]]
    assert otros and not any("peloton" in x for x in otros)
