"""docs/PLAN_CONECTAR.md section 6: POST /api/app/conexion/estado, `web.cli conexiones`, the admin panel line, export and deletion."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

from ayudas import HOY, listo
from dashboard import i18n
from web import cli, cuenta
from web.modelos import ConnectionReport, Usuario
from web.sources import connection_reports as reports

from test_web_sources import act, body, send

CASES_FILE = Path(__file__).resolve().parent.parent / "apps" / "shared" / "connection_cases.json"
URL = "/api/app/conexion/estado"


def state(cl, case="waiting", source="strava", **kw):
    d = {"plataforma": "android", "elegida": source, "caso": case, "primero": "assumed", "segundo": "ok", "motivo": "cambio", **kw}
    return cl.post(URL, content=json.dumps(d))


def stored(ctx):
    with ctx.sesiones() as db:
        return list(db.scalars(select(ConnectionReport).order_by(ConnectionReport.id)))


def test_the_cases_are_the_ones_of_the_shared_table():
    rows = json.loads(CASES_FILE.read_text())["rows"]
    assert {r["case"] for r in rows} == set(reports.CASES)
    assert {r[k] for r in rows for k in ("first", "second")} <= set(reports.LINKS)


def test_every_case_has_plain_words_in_both_languages():
    for language in ("es", "en"):
        for case in reports.CASES:
            key = f"adm.panel.conn.{case}"
            assert i18n.t(key, language) != key, (language, key)


def test_session_required_and_no_key_needed(web_ctx):
    assert state(web_ctx.cliente()).status_code == 401
    uid, cl = listo(web_ctx)
    assert state(cl).json() == {"ok": True, "llegada": None}


def test_unknown_case_or_platform_and_bad_bodies(web_ctx):
    uid, cl = listo(web_ctx)
    assert state(cl, case="nope").status_code == 422
    assert state(cl, case=["waiting"]).status_code == 422
    assert state(cl, plataforma="windows").status_code == 422
    assert cl.post(URL, content="[1]").status_code == 422
    assert cl.post(URL, content="{").status_code == 400
    assert state(cl, datos={"modelo": "x" * 9000}).status_code == 413
    assert not stored(web_ctx)


def test_only_known_data_is_kept_and_nothing_breaks(web_ctx):
    uid, cl = listo(web_ctx)
    r = state(cl, primero="green", motivo=7, source="Not A Source", linea=[[5, "step1"], [1, "nope"], "x", [-1, "step2"]], datos={
        "modelo": "Pixel 8", "marca": "a\u0000b", "android": 34, "instalada": "si", "segundo_plano": False, "permisos": ["READ_EXERCISE", 3, {}],
        "distancia": 5000, "correo": "a@x.com", "excepcion": "java.lang.SecurityException", "ultimo_error": "could not read a@x.com",
        "conectada_hace_min": 10 ** 30, "lectura": {"entrenos": 2, "apps": ["com.strava"], "solo_distancia": True, "km": 3},
        "nueva": "x"})
    assert r.status_code == 200
    (row,) = stored(web_ctx)
    assert (row.elegida, row.primero, row.motivo, row.linea) == (None, None, None, [[5, "step1"]])
    assert row.datos == {"modelo": "Pixel 8", "android": "34", "instalada": True, "segundo_plano": False, "permisos": ["READ_EXERCISE", "3"],
                         "excepcion": "java.lang.SecurityException", "lectura": {"entrenos": 2, "apps": ["com.strava"], "solo_distancia": True}}
    for datos in (None, [], "x", {"permisos": "x", "lectura": []}):
        assert state(cl, datos=datos).status_code == 200


def test_one_row_per_change_of_case(web_ctx):
    uid, cl = listo(web_ctx)
    for case in ("step1", "step1", "step2", "step1"):
        state(cl, case)
    state(cl, "step1", source="garmin")
    state(cl, "choose", source=None)
    state(cl, "choose", source=None)
    assert [(r.elegida, r.caso, r.veces) for r in stored(web_ctx)] == [
        ("strava", "step1", 2), ("strava", "step2", 1), ("strava", "step1", 1), ("garmin", "step1", 1), (None, "choose", 2)]


def test_old_and_surplus_rows_go_on_write(web_ctx):
    uid, cl = listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY - timedelta(days=200)
    state(cl, "step1")
    web_ctx.app.state.reloj = lambda: HOY
    state(cl, "step2")
    assert [r.caso for r in stored(web_ctx)] == ["step2"]
    for i in range(reports.KEPT_ROWS + 5):
        state(cl, "waiting" if i % 2 else "step1")
    assert len(stored(web_ctx)) == reports.KEPT_ROWS


def test_rate_limit(web_ctx):
    uid, cl = listo(web_ctx)
    codes = [state(cl).status_code for _ in range(reports.PER_HOUR + 1)]
    assert codes[-2:] == [200, 429]


def run(ident, **kw):
    return act(ident, app="com.strava", **kw)


def test_the_arrival_of_the_chosen_source(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act("garmin")))   # a Garmin run proves nothing about Strava
    assert state(cl).json()["llegada"] is None
    send(cl, body(run("s", inicio="2026-11-24T07:00:00-06:00", fin="2026-11-24T07:30:00-06:00", distancia_m=5230)))
    got = state(cl, "arrived").json()["llegada"]
    assert got == {"app": "com.strava", "km": 5.23, "duracion_s": 1750, "hace_min": 28 * 60 + 30, "cuenta": True, "motivo": None}
    assert state(cl, source="garmin").json()["llegada"]["app"].startswith("com.garmin")
    assert state(cl, source=None, case="choose").json()["llegada"] is None
    assert state(cl, source="adidas").json()["llegada"] is None


def test_the_arrival_says_why_it_does_not_count(web_ctx):
    uid, cl = listo(web_ctx)
    long = {"inicio": "2026-11-25T07:00:00-06:00", "fin": "2026-11-25T09:00:00-06:00", "duracion_s": 7000, "fc_prom": None, "fc_max": None}
    send(cl, body(act("g", app="com.garmin.android.apps.connectmobile", distancia_m=12000, **long)))
    assert state(cl, source="garmin").json()["llegada"]["motivo"] == "sin_pulso"
    send(cl, {"fuente": "hc", "actividades": [], "borradas": ["g"]})
    send(cl, body(run("t", distancia_m=12000, extras={"HKWasUserEntered": True}, **long)))
    assert state(cl).json()["llegada"]["motivo"] == "a_mano"
    send(cl, {"fuente": "hc", "actividades": [], "borradas": ["t"]})
    send(cl, body(run("p", distancia_m=30000, **long | {"duracion_s": 3000})))
    assert state(cl).json()["llegada"]["motivo"] == "ritmo"
    send(cl, {"fuente": "hc", "actividades": [], "borradas": ["p"]})
    send(cl, body(act("w"), run("d", fc_prom=None, fc_max=None)))   # the same run from the watch wins
    got = state(cl).json()["llegada"]
    assert (got["cuenta"], got["motivo"]) == (False, "duplicada")


def test_a_row_with_no_app_is_no_arrival(web_ctx):
    uid, cl = listo(web_ctx)
    send(cl, body(act(app=None)))
    for source in reports.apps.SOURCES:
        assert state(cl, source=source).json()["llegada"] is None, source


def run_cli(ctx, capsys, *args):
    assert cli.main(["conexiones", *args], settings=ctx.settings, motor=ctx.motor) == 0
    return capsys.readouterr().out


def test_cli_prints_numbers_only(web_ctx, capsys):
    uid, cl = listo(web_ctx, "persona@x.com")
    other, cl2 = listo(web_ctx, "otra@x.com")
    web_ctx.app.state.reloj = lambda: datetime.now(timezone.utc)   # the command counts its days from the real clock
    state(cl, "step2")
    state(cl, "arrived")
    state(cl2, "permission_denied", datos={"modelo": "Pixel 8"})
    out = run_cli(web_ctx, capsys)
    assert "strava android: chose=2 permission=1 arrived=1" in out and f"stuck permission_denied: 1 (#{other})" in out
    assert "@" not in out and "persona" not in out
    assert run_cli(web_ctx, capsys, "--caso", "arrived").strip() == f"#{uid} android strava arrived"
    history = run_cli(web_ctx, capsys, "--cuenta", f"#{other}")
    assert json.loads(history.splitlines()[1])["datos"] == {"modelo": "Pixel 8"}
    assert run_cli(web_ctx, capsys, "--cuenta", "persona@x.com", "--caso", "step2").splitlines()[0] == f"#{uid}: 1"
    assert cli.main(["conexiones", "--cuenta", "nadie@x.com"], settings=web_ctx.settings, motor=web_ctx.motor) == 1


def test_export_and_deletion(web_ctx):
    uid, cl = listo(web_ctx)
    state(cl, datos={"modelo": "Pixel 8"})
    with web_ctx.sesiones() as db:
        user = db.get(Usuario, uid)
        (row,) = cuenta.datos_de(db, user)["conexiones_estado.json"]
        assert (row["caso"], row["datos"]) == ("waiting", {"modelo": "Pixel 8"})
        cuenta.borrar_cuenta(db, user)
    assert not stored(web_ctx)


def test_the_admin_panel_says_the_last_case_in_words(web_ctx):
    admin, cl = listo(web_ctx, "pedro@example.com")
    uid, person = listo(web_ctx, "persona@x.com")
    state(person, "ran_not_seen")
    html = cl.get(f"/admin/panel/{uid}").text
    assert i18n.t("adm.panel.conn.ran_not_seen", "es") in html and "Strava" in html
    assert i18n.t("adm.panel.conn.none", "es") in cl.get(f"/admin/panel/{admin}").text
