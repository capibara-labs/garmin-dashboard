"""Moving a group's route of an old zone UNDER WAY to the ordered trip (the group's own switch on). The person's part: `test_mover_en_curso.py`."""
import pytest
import sqlalchemy as sa

from dashboard.etapas import stage_km
from viaje import orden
from web import viaje_grupo, viajes_en_orden
from web.modelos import ChatMensaje, MiembroGrupo, Sello, Viaje, ViajeTramo
from test_web_viaje_grupo import Mundo

CASOS = [("yucatan", "chichen", "yucatan_orden", "yu_progreso", "yu_izamal"),
         ("holanda", "amsterdam", "holanda_orden", "ho_kinderdijk", "ho_maastricht"),
         ("camino_primitivo", "grandas", "camino_santiago", "cp_salas", "cp_tineo")]


def equipo(zona, sid, caminando=False):
    return stage_km(next(s["km"] for s in orden.load(zona)["stages"] if s["id"] == sid), alone=False, walking=caminando)


def prender(m):
    with m.ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)


def trip(m, quien="Ana"):
    return m.ver(quien).json()["orden"]["viajes"]


def viaje(m):
    with m.ctx.sesiones() as db:
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        return v.pais, v.ruta


@pytest.mark.parametrize("vieja, ruta, zona, primera, segunda", CASOS)
def test_km_below_a_stage_stay_in_it_and_each_members_own_km_move_with_them(web_ctx, vieja, ruta, zona, primera, segunda):
    m = Mundo(web_ctx)
    assert m.elegir(ruta, "Ana", pais=vieja).status_code == 200
    m.corre("Ana", 21, 6.0)
    m.corre("Beto", 21, 4.0)
    m.dia(21)
    prender(m)
    t = next(x for x in trip(m) if x["pais"] == zona)
    e = next(x for x in t["etapas"] if x["id"] == primera)
    assert t["activo"] and t["ruta_actual"] == primera and e["km_hechos"] == 10.0 and e["km"] == round(equipo(zona, primera), 1)
    assert {x["nombre"]: x["km"] for x in t["miembros"]}["Ana P"] == 6.0 and {x["nombre"]: x["km"] for x in t["miembros"]}["Beto P"] == 4.0
    assert viaje(m) == (zona, primera)
    with web_ctx.sesiones() as db:
        assert not db.scalars(sa.select(Sello).where(Sello.clave == f"g{m.gid}")).all()


def test_over_one_stage_the_group_stamps_it_and_the_rest_goes_on(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200   # 150 km for the team; Progreso is 58
    m.corre("Ana", 21, 40.0)
    m.corre("Beto", 21, 30.0)
    m.dia(21)
    prender(m)
    t = next(x for x in trip(m) if x["pais"] == "yucatan_orden")
    por = {e["id"]: e for e in t["etapas"]}
    assert por["yu_progreso"]["hecha"] and t["ruta_actual"] == "yu_izamal" and por["yu_izamal"]["km_hechos"] == 12.0
    with web_ctx.sesiones() as db:
        assert {s.ruta for s in db.scalars(sa.select(Sello).where(Sello.clave == f"g{m.gid}"))} >= {"yu_progreso"}


def test_a_paused_member_and_a_late_joiner_keep_todays_rules_and_a_back_dated_run_counts_once(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200
    m.corre("Ana", 21, 5.0)
    m.corre("Beto", 21, 3.0)
    m.dia(21)
    with web_ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"]).values(pausado=True))
        db.commit()
    prender(m)
    t = next(x for x in trip(m) if x["pais"] == "yucatan_orden")
    assert t["ruta_actual"] == "yu_progreso" and next(e for e in t["etapas"] if e["id"] == "yu_progreso")["km_hechos"] == 8.0
    m.corre("Beto", 21, 2.0, clave="tarde")   # a late sync of the same day
    for _ in range(3):
        t = next(x for x in trip(m) if x["pais"] == "yucatan_orden")
    assert next(e for e in t["etapas"] if e["id"] == "yu_progreso")["km_hechos"] == 10.0
    with web_ctx.sesiones() as db:
        assert {x.ruta for x in db.scalars(sa.select(ViajeTramo))} == {"yu_progreso"}


def test_walking_group_stays_walking(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan", version="caminar").status_code == 200
    m.corre("Ana", 21, 3.0, tipo="walking")
    m.dia(21)
    prender(m)
    t = next(x for x in trip(m) if x["pais"] == "yucatan_orden")
    assert viaje(m) == ("yucatan_orden", "yu_progreso__caminata") and t["version"] == "caminar"
    assert next(e for e in t["etapas"] if e["id"] == "yu_progreso")["km"] == round(equipo("yucatan_orden", "yu_progreso", True), 1)


def test_the_notice_comes_once_to_each_member_and_never_to_a_late_joiner(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200
    m.corre("Ana", 21, 17.0)
    m.dia(21)
    prender(m)
    avisos = {q: next(x for x in trip(m, q) if x["pais"] == "yucatan_orden").get("aviso") for q in ("Ana", "Beto")}
    assert all(a and "17" in a["texto"] and "Progreso" in a["texto"] for a in avisos.values())
    assert "grupo" in avisos["Ana"]["texto"] and next(x for x in trip(m, "Ana") if x["pais"] == "yucatan_orden").get("aviso") == avisos["Ana"]   # all day
    m.dia(22)
    assert next(x for x in trip(m, "Ana") if x["pais"] == "yucatan_orden").get("aviso") is None
    assert next(x for x in trip(m, "Beto") if x["pais"] == "yucatan_orden").get("aviso") is None
    m.dia(21)
    with web_ctx.sesiones() as db:
        m.nuevo(db, "Dani")
        db.commit()
    assert next(x for x in trip(m, "Dani") if x["pais"] == "yucatan_orden").get("aviso") is None


def test_group_switch_off_changes_nothing_and_turning_it_off_after_the_move_loses_no_km(web_ctx):
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200
    m.corre("Ana", 21, 7.0)
    m.dia(21)
    assert "orden" not in m.ver().json() and viaje(m) == ("yucatan", "chichen")
    prender(m)
    assert trip(m) and viaje(m) == ("yucatan_orden", "yu_progreso")
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, False)
    r = m.ver()
    assert r.status_code == 200 and "orden" not in r.json()
    with web_ctx.sesiones() as db:
        assert {t.ruta for t in db.scalars(sa.select(ViajeTramo))} == {"yu_progreso"}
        assert sum(t.km_fijo or 0.0 for t in db.scalars(sa.select(ViajeTramo))) == 7.0
    prender(m)
    assert next(e for x in trip(m) if x["pais"] == "yucatan_orden" for e in x["etapas"] if e["id"] == "yu_progreso")["km_hechos"] == 7.0


def test_the_group_picker_does_not_list_a_replaced_zone(web_ctx):
    m = Mundo(web_ctx)
    prender(m)
    d = m.ver().json()
    assert not {"yucatan", "holanda", "camino_primitivo"} & {p["id"] for p in d["paises"]}
    assert not {"yucatan", "holanda", "camino_primitivo"} & {p["id"] for p in m.cl["Ana"].get(f"/api/grupos/{m.gid}/viaje?pais=yucatan").json()["paises"]}


def test_saved_km_of_paused_left_and_deleted_members_complete_the_stage_and_go_on(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto", "Carla", "Dani"))
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200
    for q in ("Ana", "Beto", "Carla", "Dani"):
        m.corre(q, 21, 30.0)
    m.dia(21)
    with web_ctx.sesiones() as db:
        v = db.scalar(sa.select(Viaje).where(Viaje.grupo_id == m.gid))
        d = viaje_grupo._Datos(db, v, m.gid)
        for t in d.tramos:
            if t.usuario_id != m.ids["Ana"]:
                t.km_fijo, t.cerrado = 30.0, True
                t.usuario_id = None if t.usuario_id == m.ids["Dani"] else t.usuario_id
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]).values(pausado=True))
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"]))
        db.commit()
    prender(m)
    t = next(x for x in trip(m) if x["pais"] == "yucatan_orden")
    por = {e["id"]: e for e in t["etapas"]}
    assert por["yu_progreso"]["hecha"] and t["ruta_actual"] == "yu_izamal" and por["yu_izamal"]["km_hechos"] == 62.0   # 120 km in all: 58 + 62
    with web_ctx.sesiones() as db:
        assert not [x for x in db.scalars(sa.select(ViajeTramo)) if orden.zone_of(x.ruta) is None]
        assert sum(x.km_fijo or 0.0 for x in db.scalars(sa.select(ViajeTramo)) if x.cerrado and not x.usuario_id) == 30.0   # the deleted account's km still count


def test_the_move_writes_no_arrival_in_the_chat_and_the_next_real_arrival_does(web_ctx):
    """The dress rehearsal: up to 4 «¡Llegaron a X!» at once of places the group had passed weeks ago."""
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200
    m.corre("Ana", 21, 40.0)
    m.corre("Beto", 21, 30.0)
    m.dia(21)

    def llegadas():
        with web_ctx.sesiones() as db:
            return [c.dato["lugar"] for c in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.tipo == "auto")) if c.dato["tipo"] == "llegada"]
    antes = llegadas()
    prender(m)
    assert next(x for x in trip(m) if x["pais"] == "yucatan_orden")["ruta_actual"] == "yu_izamal"   # Progreso was completed by the move
    assert llegadas() == antes
    m.corre("Ana", 22, 145.0)
    m.dia(22)
    trip(m)
    assert "Izamal" in llegadas()


def test_the_old_stamps_of_every_member_are_delivered_before_the_move_stamps_them(web_ctx, monkeypatch):
    """Whoever opens the app first moves the group: a member who had been to Progreso 3 times with it keeps those 3 (plus the one of the move)."""
    from datetime import date
    m = Mundo(web_ctx)
    assert m.elegir("chichen", "Ana", pais="yucatan").status_code == 200
    m.corre("Ana", 21, 40.0)
    m.corre("Beto", 21, 30.0)
    m.dia(21)
    dia = date(2026, 10, 1)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids["Beto"], pais="yucatan", ruta="progreso", clave=f"g{m.gid}", grupo_nombre="Equipo", fecha=dia, idas=3, ultima=dia))
        db.commit()
    monkeypatch.setattr(viajes_en_orden, "PARA_TODOS", True)   # on for everybody at once: nobody's stamps were delivered yet
    trip(m, "Ana")
    with web_ctx.sesiones() as db:
        s = db.scalar(sa.select(Sello).where(Sello.usuario_id == m.ids["Beto"], Sello.ruta == "yu_progreso", Sello.clave == f"g{m.gid}"))
        assert (s.idas, s.fecha) == (4, dia)
