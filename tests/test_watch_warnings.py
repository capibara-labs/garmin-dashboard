"""Quiet warnings about missing watch data (dashboard/metricas/watch.py, web/watch_warnings.py) and their painting."""
import shutil
from datetime import date, timedelta

import pytest

from dashboard.metricas import watch
from web.modelos import ActividadManual, AvisoOculto, ConexionFuente, Noche, SourceDiagnostic

TODAY = date(2026, 12, 22)
ALL = [p for group in watch.ANDROID_PERMISSIONS.values() for p in group]


def ago(n):
    return TODAY - timedelta(days=n)


def check(workouts=(), sleep=(), hrv=(), resting=(), permissions=None, hidden=frozenset(), connected_days=None):
    rows = [(ago(n), f"m{n}", heart) for n, heart in workouts]
    return watch.warnings(TODAY, rows, [ago(n) for n in sleep], [ago(n) for n in hrv], [ago(n) for n in resting], permissions, hidden,
                          connected_days=connected_days)


def test_android_missing_permissions_give_one_counted_line():
    one = check(permissions=[p for p in ALL if p != "READ_SLEEP"])
    assert one["missing"] == ["sleep"] and one["summary"] == {"motivo": "permiso", "id": "reloj_permiso", "n": 1, "todo": False}
    two = check(permissions=[p for p in ALL if p not in ("READ_SLEEP", "READ_HEART_RATE")])
    assert two["summary"]["n"] == 2


def test_a_kind_that_never_arrived_with_permission_never_warns():
    for permissions in (ALL, None):
        out = check(workouts=[(1, False), (2, False), (3, False), (4, False)], permissions=permissions)
        assert out == {"missing": [], "summary": None, "stopped": False, "never": False, "sleep_nights": None, "heart": None}


@pytest.mark.parametrize("days, expected", [(2, None), (3, 3), (None, None)])
def test_no_workout_ever_days_after_connecting_says_check_the_steps(days, expected):
    out = check(sleep=[1], permissions=ALL, connected_days=days)
    assert out["never"] is (expected is not None)
    assert out["summary"] == (expected and {"motivo": "nunca", "id": "reloj_nunca", "n": expected, "todo": False})


def test_one_workout_is_enough_and_not_now_hides_the_never_line():
    assert check(workouts=[(1, True)], connected_days=30)["summary"] is None
    hidden = check(connected_days=30, hidden={"reloj_nunca"})
    assert hidden["summary"] is None and hidden["never"] is True   # the dot of Ajustes stays
    missing = check(permissions=[], connected_days=30)
    assert missing["summary"]["motivo"] == "permiso"   # a missing permission is the more exact reason


@pytest.mark.parametrize("days, expected", [(6, None), (7, 7)])
def test_workouts_stop_after_seven_days(days, expected):
    alone = check(workouts=[(days, True)], permissions=ALL)["summary"]
    assert (alone and alone["n"]) == expected and (alone is None or alone["todo"] is True)
    with_sleep = check(workouts=[(days, True)], sleep=[0])["summary"]
    assert (with_sleep and with_sleep["todo"]) == (None if expected is None else False)


@pytest.mark.parametrize("last, expected", [(2, None), (3, 3)])
def test_sleep_stops_after_three_nights(last, expected):
    assert check(workouts=[(0, True)], sleep=[last])["sleep_nights"] == expected


def test_heart_rate_stopped_needs_three_in_a_row_after_having_had_it():
    workouts = [(9, False), (8, True), (3, False), (2, False), (1, False)]
    assert check(workouts=workouts)["heart"] == {"ids": ["m3", "m2", "m1"], "permiso": False}
    assert check(workouts=workouts[:-1])["heart"] is None
    denied = check(workouts=workouts, permissions=[p for p in ALL if p != "READ_HEART_RATE"])["heart"]
    assert denied == {"ids": ["m9", "m3", "m2", "m1"], "permiso": True}


def test_not_now_hides_only_that_reason():
    permissions = [p for p in ALL if p != "READ_SLEEP"]
    out = check(workouts=[(20, True)], permissions=permissions, hidden={"reloj_permiso"})
    assert out["summary"]["motivo"] == "parado" and out["missing"] == ["sleep"]
    assert check(workouts=[(20, True)], permissions=permissions, hidden={"reloj_permiso", "reloj_parado"})["summary"] is None


# ---- the web ----

def today_of_the_app():
    from test_pantallas_node import HOY
    return HOY.date()

APP = {"User-Agent": "x AhiLaLlevasApp/1.0 (android)"}


def person(web_ctx, permissions, extra=None, with_data=False):
    from test_pantallas_node import Mundo
    world = Mundo(web_ctx)
    uid, client = world.persona("Datos", con_datos=with_data)

    def add(db):
        db.add(ConexionFuente(usuario_id=uid, key_hash="h" * 64))
        data = {"permisos": permissions, "android": "16"} if permissions is not None else {"permisos": ["workout"], "ios": "19", **(extra or {})}
        db.add(SourceDiagnostic(usuario_id=uid, fuente="hc", datos=data))
        db.add(ActividadManual(usuario_id=uid, origen="hc", source_id="a", fecha=today_of_the_app() - timedelta(days=30), tipo="correr",
                               distancia_m=5000, duracion_s=1800))
        db.commit()
    with web_ctx.sesiones() as db:
        add(db)
    return world, uid, client


def data_of(client, app=True):
    return client.get("/data.json", headers=APP if app else {}).json()


def test_data_json_warns_only_inside_the_app(web_ctx):
    _, uid, client = person(web_ctx, [p for p in ALL if p != "READ_SLEEP"])
    assert "avisos_reloj" not in data_of(client, app=False)["ui"]
    inside = data_of(client)
    assert inside["ui"]["avisos_reloj"]["hoy"]["motivo"] == "permiso" and inside["sleep_card"]["missing"] == "permiso"
    with web_ctx.sesiones() as db:
        db.add(AvisoOculto(usuario_id=uid, aviso_id="reloj_permiso", huella="0"))
        db.commit()
    after = data_of(client)
    assert after["ui"]["avisos_reloj"]["hoy"]["motivo"] == "parado" and after["sleep_card"]["missing"] == "permiso"
    assert 'class="punto-falta"' in client.get("/ajustes", headers=APP).text


def test_no_sleep_card_when_the_permission_is_given_and_the_watch_sends_nothing(web_ctx):
    _, uid, client = person(web_ctx, ALL)
    assert data_of(client)["sleep_card"] is None
    with web_ctx.sesiones() as db:
        db.add(Noche(usuario_id=uid, fecha=today_of_the_app() - timedelta(days=10), fuente="hc", dormido_s=25000))
        db.commit()
    card = data_of(client)["sleep_card"]
    assert card["missing"] == "parado" and card["nights"] >= 9 and card["rows"] == []


def test_iphone_keeps_the_sleep_card_only_while_never_asked(web_ctx):
    _, uid, client = person(web_ctx, None, {"sueno_intervalos": 0, "sueno_pedir": "si"})
    assert data_of(client)["sleep_card"]["missing"] == "permiso"
    with web_ctx.sesiones() as db:
        db.add(SourceDiagnostic(usuario_id=uid, fuente="apple", datos={"permisos": ["workout"], "ios": "19", "sueno_intervalos": 0}))
        db.commit()
    assert data_of(client)["sleep_card"] is None


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_site_paints_the_line_and_the_workout_detail_only_with_the_bridge(web_ctx):
    from test_pantallas_node import pintar
    world, _, client = person(web_ctx, ALL, with_data=True)
    answers = world.capturar(client)
    answers["/data.json"]["ui"]["avisos_reloj"] = {"hoy": {"motivo": "permiso", "id": "reloj_permiso", "n": 2, "todo": False},
                                                   "sin_pulso": {"ids": ["m1"], "permiso": True}}

    def paint(bridge):
        setup = "$('app').dataset.csrf = 'c'; window.AhiApp = { conectarReloj() {} }; renderHoy(datos); await asentar(40);" if bridge else ""
        script = setup + """
const line = document.querySelector(".reloj-aviso"), detail = lineaSinPulso({ id: "m1" });
return { line: line && line.textContent, detail: detail && detail.textContent, other: lineaSinPulso({ id: "m2" }) };"""
        result = pintar(answers, ["#hoy"], guion=script)
        assert result["errores"] == [], "\n".join(result["errores"])[:3000]
        return result["guion"]

    inside = paint(True)
    assert "Faltan 2 permisos de tu reloj" in inside["line"] and "Revisar" in inside["line"] and "Ahora no" in inside["line"]
    assert "Sin pulso" in inside["detail"] and "Dar permiso" in inside["detail"] and inside["other"] is None
    assert paint(False) == {"line": None, "detail": None, "other": None}
    answers["/data.json"]["ui"]["avisos_reloj"] = {"hoy": {"motivo": "nunca", "id": "reloj_nunca", "n": 4, "todo": False}, "sin_pulso": None}
    never = pintar(answers, ["#hoy"], guion="""$('app').dataset.csrf = 'c'; window.AhiApp = { conectarReloj() {} }; renderHoy(datos); await asentar(40);
return document.querySelector(".reloj-aviso").textContent;""")
    assert never["errores"] == [], "\n".join(never["errores"])[:3000]
    assert "Conectaste tu reloj hace 4 días y no ha llegado ningún entreno" in never["guion"] and "Ver los pasos" in never["guion"]


def test_connected_days_ago_without_a_workout_warns_in_the_data_json(web_ctx):
    from datetime import datetime
    from sqlalchemy import delete, update
    _, uid, client = person(web_ctx, ALL)
    with web_ctx.sesiones() as db:
        db.execute(delete(ActividadManual).where(ActividadManual.usuario_id == uid))
        db.commit()
    assert data_of(client)["ui"]["avisos_reloj"]["hoy"] is None   # connected just now
    with web_ctx.sesiones() as db:
        old = datetime.combine(today_of_the_app() - timedelta(days=5), datetime.min.time())
        db.execute(update(ConexionFuente).where(ConexionFuente.usuario_id == uid).values(created_at=old))
        db.commit()
    assert data_of(client)["ui"]["avisos_reloj"]["hoy"] == {"motivo": "nunca", "id": "reloj_nunca", "n": 5, "todo": False}


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_site_paints_the_way_out_of_the_old_connection(web_ctx):
    """A card to connect the watch (only inside the app), then one dialog that asks to disconnect."""
    from test_pantallas_node import pintar
    world, _, client = person(web_ctx, ALL, with_data=True)
    answers = world.capturar(client)

    def paint(step, bridge):
        answers["/data.json"]["ui"]["tube_dialog"] = {"paso": step, "titulo": "TITULO", "texto": "TEXTO", "si": "SI", "no": "NO"}
        setup = "window.AhiApp = { conectarReloj() {} };" if bridge else ""
        result = pintar(answers, ["#hoy"], guion=setup + """
const opened = []; const make = DS.dialogo;
DS.dialogo = (o) => { const d = make(o); d.showModal = () => opened.push(d.textContent); return d; };
$('app').dataset.csrf = 'c'; tubeDialogShown = null; pintarFormaVieja(); pintarFormaVieja(); await asentar(40);
return { opened, page: $("repo-estado").textContent };""")
        assert result["errores"] == [], "\n".join(result["errores"])[:3000]
        return result["guion"]

    card = paint("conectar", True)
    assert card["opened"] == [] and "TITULO" in card["page"] and "SI" in card["page"]
    assert "TITULO" not in paint("conectar", False)["page"]
    for step in ("desconectar", "borrar"):
        asked = paint(step, True)
        assert len(asked["opened"]) == 1 and "TITULO" in asked["opened"][0] and "SI" in asked["opened"][0] and "TITULO" not in asked["page"]
