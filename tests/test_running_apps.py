"""docs/PLAN_CONECTAR.md section 7: a long run from Strava or adidas Running counts with no heart rate."""
import json

from sqlalchemy import select

from ayudas import listo
from web.modelos import ActividadManual
from web.sources import apps

from test_web_sources import act, body, rows, send

STRAVA = "com.strava"


def long_run(i="a1", **kw):
    return act(i, **{"fin": "2026-11-25T09:30:00-06:00", "distancia_m": 21000, "duracion_s": 7200, "fc_prom": None, "fc_max": None,
                     "app": STRAVA, **kw})


def test_prefixes_match_only_at_a_dot_boundary():
    for app in ("com.strava", "com.strava.stravaride", "com.runtastic.android", "com.runtastic.Runtastic"):
        assert apps.is_running_app(app), app
    for app in (None, "", "com.stravafake", "com.runtasticx.android", "com.garmin.connect", "com.apple.health.1234-AB"):
        assert not apps.is_running_app(app), app
    assert apps.is_from("com.apple.health.1234-AB", "apple")
    assert apps.is_from("com.unknown.watch", "other") and not apps.is_from("com.strava", "other")


def test_a_long_run_from_a_running_app_counts_with_no_pulse(web_ctx):
    uid, cl = listo(web_ctx)
    assert send(cl, body(long_run())).status_code == 200
    (row,) = rows(web_ctx)
    assert (row.app, row.oculta) == (STRAVA, False)
    assert "sin_pulso" not in cl.get("/data.json").json()["ui"]


def test_unknown_app_or_no_app_stays_hidden(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(long_run("a", app="com.stravafake"),
                  long_run("b", app=None, inicio="2026-11-24T07:00:00-06:00", fin="2026-11-24T09:30:00-06:00")))
    assert [r.oculta for r in rows(web_ctx)] == [True, True]


def test_typed_by_hand_and_impossible_pace_stay_hidden(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(long_run("t", extras={"HKWasUserEntered": True}),
                  long_run("p", duracion_s=1800, inicio="2026-11-24T07:00:00-06:00", fin="2026-11-24T07:30:00-06:00")))
    assert [r.oculta for r in rows(web_ctx)] == [True, True]


def test_a_row_stored_before_gets_its_app_on_the_next_read(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(long_run(app=None)))
    assert rows(web_ctx)[0].oculta
    assert send(cl, body(long_run())).json()["actualizadas"] == 1
    (row,) = rows(web_ctx)
    assert (row.app, row.oculta) == (STRAVA, False)
    send(cl, body(long_run(app=None)))   # an upload without `app` keeps the stored one
    send(cl, body(long_run(app="")))
    with web_ctx.sesiones() as db:
        assert db.scalar(select(ActividadManual.app)) == STRAVA


def test_the_app_is_in_the_data_download(web_ctx):
    from web import cuenta
    from web.modelos import Usuario
    uid, cl = listo(web_ctx)
    send(cl, body(long_run()))
    with web_ctx.sesiones() as db:
        files = cuenta.datos_de(db, db.get(Usuario, uid))
    assert json.dumps(files["actividades_manuales.json"]).count(STRAVA) == 1
