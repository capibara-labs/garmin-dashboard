"""Invariant of the move of a route under way (`web/viaje_mover.py`): NO km is left behind or made up. Over many seeded random cases, solo and group,
with open and saved tramos (earlier attempts; a group's paused, left and deleted-account members), running and walking, the three zones, 0 to 5 stages
crossed: the km of the lap before the move == the lengths of the stages the move completed + the km in the stage under way after it (per member too, for
groups). Also after reading twice, after a late run and after deleting it, and the notice says that same total.
Tolerance: 0.011 km per stage completed (a saved tramo never fills a stage up to its line; the live crossing rounds the fixed km up to 0.001) plus
0.06 km of display rounding (the screen shows 1 decimal)."""
import random

import pytest
import sqlalchemy as sa

from dashboard.etapas import stage_km
from viaje import orden
import viaje as datos_viaje
from web import viaje_estado, viaje_grupo, viajes_en_orden
from web.modelos import AvisoOculto, DatoGarmin, MiembroGrupo, Sello, Usuario, Viaje, ViajeTramo
from ayudas import HOY  # noqa: F401
from test_mover_en_curso import api, empezar_viejo, trip
from test_viaje_etapas import D0, correr, persona, prender, viaje_de
from test_web_viaje_grupo import Mundo

ZONAS = [("yucatan", "vuelta", "yucatan_orden"), ("holanda", "vuelta_holanda", "holanda_orden"), ("camino_primitivo", "fisterra", "camino_santiago")]
SEMILLAS = range(18)


def largo_etapa(zona, ruta_id, solo):
    equipo = next(s["km"] for s in orden.load(zona)["stages"] if s["id"] == datos_viaje.ruta_base(ruta_id))
    return stage_km(equipo, alone=solo, walking=datos_viaje.es_caminata(ruta_id))


def tope_etapas(zona, caminando, solo, n=5):
    """The km of the first `n` stages: the most a case runs (0 to 5 stages crossed; never a second lap)."""
    return sum(stage_km(s["km"], alone=solo, walking=caminando) for s in orden.load(zona)["stages"][:n]) * 0.97


def km_old_route(vieja, ruta_id):
    lista = datos_viaje.cargar(vieja)["rutas_caminata" if datos_viaje.es_caminata(ruta_id) else "rutas"]
    return next(r["km"] for r in lista if r["id"] == ruta_id)


def total_del_viaje(db, viaje, grupo_id=None):
    """{user: km} of every tramo of the trip: the saved ones by `km_fijo`, the open ones as the screen counts them."""
    por = {}
    if grupo_id is None:
        usuario = db.get(Usuario, viaje.usuario_id)
        for t in viaje_estado._tramos(db, viaje):
            por[t.usuario_id] = por.get(t.usuario_id, 0.0) + (max(0.0, t.km_fijo or 0.0) if t.cerrado else viaje_estado._km_del_tramo(db, usuario, t))
    else:
        d = viaje_grupo._Datos(db, viaje, grupo_id)
        for t in d.tramos:
            por[t.usuario_id] = por.get(t.usuario_id, 0.0) + (max(0.0, t.km_fijo or 0.0) if t.cerrado else d.km_vivo(t))
    return por


def hecho_por_el_movimiento(db, uid_o_gid, zona, grupo):
    """Total length of the stages the move completed (real stamps: not the backfill's, not the places passed) + the km of the stage under way."""
    if grupo:   # a stage can be completed with nobody to give the stamp to (the members who ran in it left): the closed laps tell
        rutas = {t.ruta for t in db.scalars(sa.select(ViajeTramo).join(Viaje, Viaje.id == ViajeTramo.viaje_id).where(Viaje.grupo_id == uid_o_gid,
                                                                                                                       ViajeTramo.terminado.is_(True)))}
        return sum(largo_etapa(zona, r, False) for r in rutas), len(rutas)
    clave = "p"
    filas = db.scalars(sa.select(Sello).where(Sello.pais == zona, Sello.clave == clave, Sello.relleno.is_(None), Sello.de_paso.is_not(True),
                                              Sello.usuario_id == uid_o_gid)).all()
    por_ruta = {}
    for f in filas:
        por_ruta[f.ruta] = max(por_ruta.get(f.ruta, 0), f.idas)
    return sum(largo_etapa(zona, r, not grupo) * n for r, n in por_ruta.items()), len(por_ruta)


def cuadra(cl_o_m, zona, db, ident, grupo, esperado, ver):
    d = ver()
    t = trip(d, zona) if not grupo else next(x for x in d["orden"]["viajes"] if x["pais"] == zona)
    actual = next(e for e in t["etapas"] if e["id"] == t["ruta_actual"])["km_hechos"] if t["ruta_actual"] else 0.0
    completo, n = hecho_por_el_movimiento(db, ident, zona, grupo)
    assert abs(completo + actual - esperado) <= 0.011 * n + 0.06, (completo, actual, esperado, n)
    return d


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_solo_no_km_is_left_behind_or_made_up(web_ctx, semilla):
    rnd = random.Random(1000 + semilla)
    vieja, ruta, zona = ZONAS[semilla % 3]
    caminando = rnd.random() < 0.4
    uid, cl = persona(web_ctx, f"inv{semilla}@x.com", encendido=False)
    rid = ruta + (datos_viaje.SUFIJO_CAMINATA if caminando else "")
    presupuesto = min(0.9 * km_old_route(vieja, rid), tope_etapas(zona, caminando, True))
    empezar_viejo(cl, vieja, ruta, "caminar" if caminando else "correr")
    gastado = 0.0
    for _ in range(rnd.randint(0, 3)):   # earlier attempts left saved
        km = rnd.uniform(0.5, 0.25 * presupuesto)
        gastado += km
        with web_ctx.sesiones() as db:
            correr(db, uid, D0, km)
            viaje_estado.abandonar(db, db.get(Usuario, uid), rid, D0)
        empezar_viejo(cl, vieja, ruta, "caminar" if caminando else "correr")
    vivo = rnd.uniform(0.0, max(0.1, presupuesto - gastado)) if rnd.random() < 0.85 else 0.0
    if vivo:
        with web_ctx.sesiones() as db:
            correr(db, uid, D0, vivo)
    with web_ctx.sesiones() as db:
        esperado = sum(total_del_viaje(db, viaje_de(db, uid)).values())
    prender(web_ctx, uid)
    with web_ctx.sesiones() as db:
        cuadra(cl, zona, db, uid, False, esperado, lambda: api(cl))
        for _ in range(2):   # reading again moves and counts nothing
            cuadra(cl, zona, db, uid, False, esperado, lambda: api(cl))
        assert db.scalar(sa.select(AvisoOculto.huella).where(AvisoOculto.usuario_id == uid, AvisoOculto.aviso_id == "mv:p")).split("|")[0] == f"{esperado:.1f}"
        assert db.scalar(sa.select(sa.func.count()).select_from(ViajeTramo).where(ViajeTramo.cerrado.is_(False))) == 1
        correr(db, uid, D0, 0.5)   # a late run
        cuadra(cl, zona, db, uid, False, esperado + 0.5, lambda: api(cl))
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == uid, DatoGarmin.contenido["distance"].as_float() == 500.0))
        db.commit()
        cuadra(cl, zona, db, uid, False, esperado, lambda: api(cl))


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_group_no_km_is_left_behind_or_made_up_per_member_too(web_ctx, semilla):
    rnd = random.Random(2000 + semilla)
    vieja, ruta, zona = ZONAS[semilla % 3]
    caminando = rnd.random() < 0.4
    m = Mundo(web_ctx)
    assert m.elegir(ruta, "Ana", pais=vieja, version="caminar" if caminando else None).status_code == 200
    with web_ctx.sesiones() as db:
        km_ruta = db.scalar(sa.select(ViajeTramo.km_ruta).limit(1))
    presupuesto = min(0.9 * km_ruta, tope_etapas(zona, caminando, False))
    cuota = rnd.uniform(0.0, presupuesto / 3)
    for q in ("Ana", "Beto", "Carla"):
        m.corre(q, 21, rnd.uniform(0.0, cuota) + 0.1)
    m.dia(21)
    with web_ctx.sesiones() as db:   # Beto and Carla: saved (paused / left / deleted account) or still open
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        d = viaje_grupo._Datos(db, v, m.gid)
        for nombre, estado in (("Beto", rnd.choice(["abierto", "pausado", "salio", "borrado"])), ("Carla", rnd.choice(["abierto", "pausado", "salio", "borrado"]))):
            if estado == "abierto":
                continue
            for t in d.tramos:
                if t.usuario_id == m.ids[nombre]:
                    t.km_fijo, t.cerrado = round(d.km_vivo(t), 3), True
                    t.usuario_id = None if estado == "borrado" else t.usuario_id
            if estado == "pausado":
                db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids[nombre]).values(pausado=True))
            elif estado == "salio":
                db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids[nombre]))
        db.commit()
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        antes = total_del_viaje(db, v, m.gid)
    esperado = sum(antes.values())
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)

    def ver():
        return m.ver("Ana").json()
    with web_ctx.sesiones() as db:
        cuadra(m, zona, db, m.gid, True, esperado, ver)
        for _ in range(2):
            cuadra(m, zona, db, m.gid, True, esperado, ver)
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        despues = total_del_viaje(db, v, m.gid)
        n = len({s.ruta for s in db.scalars(sa.select(Sello).where(Sello.clave == f"g{m.gid}", Sello.pais == zona))})
        assert all(abs(despues.get(u, 0.0) - antes.get(u, 0.0)) <= 0.012 * (n + 1) + 0.01 for u in set(antes) | set(despues)), (antes, despues)
        assert db.scalar(sa.select(AvisoOculto.huella).where(AvisoOculto.aviso_id == f"mv:g{m.gid}", AvisoOculto.usuario_id == m.ids["Ana"])).split("|")[0] \
            == f"{esperado:.1f}"
    m.corre("Ana", 21, 0.5, clave="tarde")   # a late run of a member whose tramo is open
    with web_ctx.sesiones() as db:
        cuadra(m, zona, db, m.gid, True, esperado + 0.5, ver)
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.clave == "tarde"))
        db.commit()
        cuadra(m, zona, db, m.gid, True, esperado, ver)
