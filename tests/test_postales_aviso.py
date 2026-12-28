"""The phone notice of the postcards (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 9): one per person per save, never twice, never for old stamps, and the
group's city push only for who does not get the postcard of that place. Without network: `ctx.push_enviados`."""
# ruff: noqa: F811
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

from ayudas import sesion_grupos
from postales_ayudas import content
from test_web_avisos_grupo import m  # noqa: F401  (m: three people with subscriptions; m.textos = what was sent)
from dashboard.etapas import stage_km
from viaje import orden
from web import avisos, push, uso, viaje_estado, viaje_etapas, viajes_en_orden
from web.modelos import ActividadManual, ChatMensaje, MiembroGrupo, NotificacionApagada, PasoLugar, Sello, Usuario, Visto

ZONE = "yucatan_orden"
STAGE = orden.stage_ids(ZONE)[0]   # to Progreso
TOWN = "dzibilchaltun"
TODAY = date(2026, 11, 20)
STAMP_URL = f"/#postal/{ZONE}/{STAGE}/p"
WALKED_URL = f"/#postal/{ZONE}/{STAGE}__caminata/p"   # the walking version of the stage


@pytest.fixture(autouse=True)
def postcards(tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["progreso", "izamal"], towns=[TOWN, "chicxulub", "tixkokob"])


def walking_km(alone=True):
    return round(stage_km(orden.load(ZONE)["stages"][0]["km"], alone=alone, walking=True), 2)


def town_km():
    town = next(t for t in orden.load(ZONE)["stages"][0]["towns"] if t["id"] == TOWN)
    return round(stage_km(town["km"], alone=True, walking=True), 2)


def record(m, who, km):
    with m.ctx.sesiones() as db:
        row = ActividadManual(usuario_id=m.ids[who], tipo="caminar", fecha=TODAY, distancia_m=km * 1000, duracion_s=36000)
        db.add(row)
        db.commit()
        return row.id


def camina(m, who, km):
    """A walk is saved and announced, as the save routes do (without their limits on what is typed by hand)."""
    row = record(m, who, km)
    with m.ctx.sesiones() as db:
        acts = [{"clave": f"m{row}", "fecha": TODAY, "clase": "caminar", "km": km}]
        avisos.avisar_actividad(db, SimpleNamespace(app=m.ctx.app), db.get(Usuario, m.ids[who]), acts)


def start(m, who="Ana"):
    """A personal walking trip to Progreso."""
    with m.ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids[who], True)
        db.commit()
    with m.ctx.sesiones() as db:
        viaje_etapas.elegir(db, db.get(Usuario, m.ids[who]), ZONE, None, TODAY, "caminar")


def sent(m):
    """(title, body, url) of the postcard notices (tag «postal»)."""
    return [(t, c, u) for t, c, u, g in m.textos if g == "postal"]


def stamp(m, who="Ana", stage=STAGE, clave="p", since=TODAY):
    with m.ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", m.ids[who], True)
        db.add(Sello(usuario_id=m.ids[who], pais=ZONE, ruta=stage, clave=clave, fecha=since or TODAY, idas=1, ultima=since or TODAY, postal_desde=since))
        db.commit()


def run(m, who="Ana"):
    with m.ctx.sesiones() as db:
        return avisos.postales(db, m.ctx.app.state.settings, [m.ids[who]], TODAY, m.ctx.app.state.mandar_push)


def flags(m, who="Ana"):
    with m.ctx.sesiones() as db:
        return [bool(x) for model in (Sello, PasoLugar)
                for x in db.scalars(sa.select(model.postal_avisada).where(model.usuario_id == m.ids[who], model.postal_desde.is_not(None)))]


def test_two_places_in_one_save_are_one_notice_and_never_again(m):
    start(m)
    camina(m, "Ana", walking_km() + 0.1)
    assert sent(m) == [("Ahí la Llevas", "Ganaste 2 postales: Dzibilchaltún y Progreso.", "/#viaje/mio/pasaporte")]
    assert flags(m) == [True, True]
    camina(m, "Ana", 1)
    assert len(sent(m)) == 1


def test_one_town_and_then_the_end_of_the_stage(m):
    start(m)
    camina(m, "Ana", town_km() + 0.1)
    assert sent(m) == [("Ahí la Llevas", "Pasaste por Dzibilchaltún. Ganaste su postal.", f"{WALKED_URL}/{TOWN}")]
    camina(m, "Ana", walking_km() - town_km())
    assert sent(m)[1:] == [("Ahí la Llevas", "¡Llegaste a Progreso! Ganaste su postal.", WALKED_URL)]


def test_opening_the_app_before_neither_loses_nor_repeats_it(m):
    start(m)
    record(m, "Ana", walking_km() + 0.1)   # the activity is in, and the app is opened before anybody announces it
    with m.ctx.sesiones() as db:
        viaje_estado.revisar(db, db.get(Usuario, m.ids["Ana"]), TODAY)
    assert flags(m) == [False, False] and sent(m) == []
    camina(m, "Ana", 0.1)
    assert [c for _, c, _ in sent(m)] == ["Ganaste 2 postales: Dzibilchaltún y Progreso."]
    camina(m, "Ana", 0.1)
    assert len(sent(m)) == 1


@pytest.mark.parametrize("off", ["type", "account"])
def test_who_does_not_want_it_is_claimed_all_the_same(m, off):
    with m.ctx.sesiones() as db:
        if off == "type":
            db.add(NotificacionApagada(usuario_id=m.ids["Ana"], tipo="postal"))
        else:
            db.get(Usuario, m.ids["Ana"]).notificaciones = False
        db.commit()
    stamp(m)
    assert run(m) == set() and sent(m) == [] and flags(m) == [True]


def test_old_stamps_never_and_they_are_claimed(m):
    stamp(m, since=TODAY - timedelta(days=3))
    stamp(m, stage="yu_izamal", since=None)   # from before, or from a backfill
    assert run(m) == set() and sent(m) == [] and flags(m) == [True]


def test_two_days_old_is_still_announced_once(m):
    stamp(m, since=TODAY - timedelta(days=2))
    assert run(m) == {(m.ids["Ana"], ZONE, "progreso")}
    assert run(m) == set() and len(sent(m)) == 1


def test_a_notice_that_could_not_be_decided_is_left_for_the_next_save(m, monkeypatch):
    from web import postales
    stamp(m)
    real = postales.announceable

    def boom(*args):
        raise RuntimeError("boom")
    monkeypatch.setattr(postales, "announceable", boom)
    assert run(m) == set() and flags(m) == [False]
    monkeypatch.setattr(postales, "announceable", real)
    assert run(m) and len(sent(m)) == 1


def test_the_same_place_alone_and_with_the_group_counts_once(m):
    stamp(m)
    stamp(m, clave=f"g{m.gid}")
    run(m)
    assert sent(m) == [("Ahí la Llevas", "¡Llegaste a Progreso! Ganaste su postal.", STAMP_URL)]


def test_the_list_of_names(m):
    assert avisos._lista(["Progreso", "Izamal"], "es") == "Progreso e Izamal"
    assert avisos._lista(["Izamal", "Progreso"], "es") == "Izamal y Progreso"
    assert avisos._lista(["A", "B", "C"], "es") == "A, B y C"
    assert avisos._lista(["A", "B", "C", "D", "E"], "es") == "A, B, C y 2 más"
    assert avisos._lista(["Progreso", "Izamal"], "en") == "Progreso and Izamal"
    assert avisos._lista(["A", "B", "C", "D"], "en") == "A, B, C and 1 more"


def group_trip(m):
    with m.ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
        db.commit()
    r = m.elegir(STAGE, pais=ZONE, version="caminar")
    assert r.status_code in (200, 303), r.text


def test_a_group_arrival_is_one_notice_each_and_who_walked_nothing_keeps_the_city_push(m):
    group_trip(m)
    km = walking_km(alone=False)
    camina(m, "Ana", km / 2)
    m.textos.clear()
    camina(m, "Beto", km / 2 + 0.2)
    # Ana, with the group's arrival; Beto also walked past both places on their own trip, so Progreso counts once; Carla walked nothing
    assert sorted(sent(m)) == [("Ahí la Llevas", "Ganaste 2 postales: Dzibilchaltún y Progreso.", "/#viaje/mio/pasaporte"),
                               ("Los Fieras", "¡Llegaron a Progreso! Ganaron su postal.", f"/#postal/{ZONE}/{STAGE}__caminata/g{m.gid}")]
    city = [c for _, c, _, g in m.textos if g == f"grupo-{m.gid}-lugar"]
    assert len(city) == 1 and "¡Llegaron a Progreso!" in city[0]   # Carla only
    with m.ctx.sesiones() as db:
        assert [x.dato["tipo"] for x in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.clave.like("grupo:%:progreso")))] == ["llegada"]


def test_with_the_postcard_type_off_the_city_push_stays(m):
    group_trip(m)
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=m.ids["Ana"], tipo="postal"))
        db.commit()
    km = walking_km(alone=False)
    camina(m, "Ana", km / 2)
    m.textos.clear()
    camina(m, "Beto", km / 2 + 0.2)
    assert len(sent(m)) == 1   # Beto
    assert len([1 for _, _, _, g in m.textos if g == f"grupo-{m.gid}-lugar"]) == 2   # Ana and Carla


def test_a_paused_member_is_not_claimed_by_the_others(m):
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]).values(pausado=True))
        db.commit()
        assert avisos._compartieron(db, db.get(Usuario, m.ids["Ana"])) == sorted([m.ids["Ana"], m.ids["Carla"]])


def test_the_type_is_in_the_settings_and_in_the_usage_counter(web_ctx):
    assert "postal" in push.TIPOS and uso.evento_valido("push:postal")
    html = sesion_grupos(web_ctx, "a@x.com").get("/notificaciones").text
    assert 'name="postal"' in html and "Tus postales" in html


@pytest.mark.parametrize("seen", [{"valor": "abierta"}, {"cerrada": TODAY}])
def test_a_postcard_already_opened_or_dismissed_in_the_app_is_not_announced(m, seen):
    stamp(m)
    with m.ctx.sesiones() as db:
        db.add(Visto(usuario_id=m.ids["Ana"], clave=f"p:{ZONE}/{STAGE}/p", primera=TODAY, **seen))
        db.commit()
    assert run(m) == set() and sent(m) == [] and flags(m) == [True]
