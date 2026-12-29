"""The usage half of /admin/panel (web/uso.resumen): seeded figures, the period, few queries."""
from datetime import datetime, timedelta

import pytest
import sqlalchemy as sa

from dashboard import i18n
from ayudas import HOY, listo
from web import uso
from web.modelos import (ActividadManual, Logro, NotificacionEnviada, Plan, Subida, SuscripcionPush, UsoDiario, Usuario)

DIA = HOY.date()   # 2026-11-25


def _uso(db, uid, dia, evento, veces=1):
    db.add(UsoDiario(usuario_id=uid, dia=dia, evento=evento, veces=veces))


def _sembrar(web_ctx):
    a, cl = listo(web_ctx, "pedro@example.com")   # admin
    b, _ = listo(web_ctx, "bea-secreta@x.com")
    c, _ = listo(web_ctx, "carlos-secreto@x.com")
    d, _ = listo(web_ctx, "dormida@x.com")
    with web_ctx.sesiones() as db:
        _uso(db, a, DIA, "abrir", 3)
        _uso(db, a, DIA, "app")
        _uso(db, a, DIA, "p:hoy", 2)
        _uso(db, b, DIA, "abrir", 2)
        _uso(db, b, DIA - timedelta(days=2), "abrir", 4)
        _uso(db, b, DIA, "p:plan", 1)
        _uso(db, b, DIA, "push:chat", 2)
        _uso(db, c, DIA - timedelta(days=20), "abrir", 1)
        _uso(db, c, DIA - timedelta(days=20), "p:hoy", 1)
        db.add(NotificacionEnviada(usuario_id=b, clave="chat:1:9"))
        db.add(NotificacionEnviada(usuario_id=b, clave="grupoact:1:x"))
        db.add(NotificacionEnviada(usuario_id=c, clave="coach:3"))
        db.add(SuscripcionPush(usuario_id=b, sesion_id="s", endpoint="https://fcm.googleapis.com/x", p256dh="p", auth="a"))
        db.add(Logro(usuario_id=b, tipo="semana", clave="2026-11-16", fecha=DIA - timedelta(days=5)))
        db.add(ActividadManual(usuario_id=b, fecha=DIA - timedelta(days=1), tipo="correr", duracion_s=1800, distancia_m=5000))
        db.add(Subida(usuario_id=c, motor="x", fecha=datetime(2026, 11, 20)))
        u = db.get(Usuario, c)
        u.repo, u.gh_instalacion = "c/garmin", 5
        db.commit()
    return a, b, c, d, cl


def usage_summary(db, day, days):
    """`uso.resumen` with the accounts the admin dashboard counts (also used by other test files)."""
    from web import admin_panel
    accounts = admin_panel._accounts(db)
    return uso.resumen(db, day, days, accounts, uso.aperturas(db, day, set(accounts)))


def _resumen(db, dias=30):
    return usage_summary(db, DIA, dias)


def test_old_address_goes_to_the_dashboard(web_ctx):
    _, other = listo(web_ctx, "a@x.com")
    assert other.get("/admin/uso").status_code == 404 and web_ctx.cliente().get("/admin/uso").status_code == 404
    _, cl = listo(web_ctx, "pedro@example.com")
    for asked, days in (("?dias=7", 7), ("?dias=90", 90), ("?dias=abc", 30), ("", 30)):
        r = cl.get(f"/admin/uso{asked}", follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (303, f"/admin/panel?dias={days}")


def test_figures_screens_and_each_person(web_ctx):
    a, b, c, d, cl = _sembrar(web_ctx)
    with web_ctx.sesiones() as db:
        res = _resumen(db)
    assert res["cifras"] == {"hoy": 2, "d7": 2, "d7_antes": 0, "d30": 3, "cuentas": 4, "aperturas_hoy": 5, "promedio7": 4.5}
    assert res["pantallas"][0] == {"pantalla": "hoy", "personas": 2, "veces": 3, "pct": 100}
    tipos = {n["tipo"]: n for n in res["notificaciones"]}
    assert tipos["chat"]["enviadas"] == 1 and tipos["chat"]["tocadas"] == 2 and tipos["grupo"]["enviadas"] == 1
    assert tipos["coach"]["enviadas"] == 1 and tipos["social"]["enviadas"] is None
    bea = res["personas"][b]
    assert bea == {"dias_activos": 2, "por_dia": 3.0, "pantallas": [("plan", 1)], "tocadas": 2, "chat": 0, "semanas": 1}
    assert res["personas"][d]["dias_activos"] == 0 and res["personas"][d]["por_dia"] is None and res["sin_entrar"] == 1
    assert res["ajustes"]["suscritas"] == 1 and (res["ajustes"]["instalada"], res["ajustes"]["abren"]) == (1, 3)
    assert res["sirve"]["semanas_completas"] == 1 and res["sirve"]["corridas"] == {"garmin": 0, "celular": 0, "app": 0, "mano": 0.2}
    assert {e["paso"]: e["n"] for e in res["embudo"]} == {"cuenta": 4, "datos": 2, "plan": 4, "corrida": 1, "entro": 2}
    assert "días" in cl.get("/admin/panel").text and cl.get(f"/admin/panel/{b}").status_code == 200


def test_runs_are_split_by_where_they_came_from_and_duplicates_do_not_count(web_ctx):
    _, b, _, _, _ = _sembrar(web_ctx)
    with web_ctx.sesiones() as db:
        for n, (origen, oculta) in enumerate((("apple", False), ("hc", False), ("app", False), ("app", True))):
            db.add(ActividadManual(usuario_id=b, fecha=DIA, tipo="correr", duracion_s=60, origen=origen, source_id=str(n), oculta=oculta))
        db.commit()
        assert _resumen(db, 7)["sirve"]["corridas"] == {"garmin": 0, "celular": 2, "app": 1, "mano": 1}


def test_the_period_moves_the_page(web_ctx):
    _, _, c, _, cl = _sembrar(web_ctx)
    assert uso.dias_de("7") == 7 and uso.dias_de("90") == 90 and uso.dias_de("5") == 30 and uso.dias_de(None) == 30 and uso.dias_de("x") == 30
    for asked, days in (("7", 7), ("90", 90), ("5", 30), ("abc", 30), ("", 30)):
        page = cl.get(f"/admin/panel?dias={asked}").text
        assert page.count('class="panel-col"') == days and f'href="/admin/panel?dias={days}" aria-current="true"' in page
    with web_ctx.sesiones() as db:
        assert _resumen(db, 7)["personas"][c]["dias_activos"] == 0 and _resumen(db, 30)["personas"][c]["dias_activos"] == 1


@pytest.mark.parametrize("language", ("es", "en"))
def test_every_screen_and_notification_has_a_name(language):
    for key in [f"scr.{p}" for p in uso.PANTALLAS] + [f"push.{t}" for t in uso.push_tipos()]:
        assert i18n.t(f"adm.panel.{key}", language)


def test_only_the_first_people_show_until_asked(web_ctx):
    _, _, _, _, cl = _sembrar(web_ctx)
    assert "data-all" not in cl.get("/admin/panel").text
    with web_ctx.sesiones() as db:
        for i in range(20):
            db.add(Usuario(correo=f"p{i}@x.com", creado=datetime(2026, 11, 1)))
        db.commit()
    page = cl.get("/admin/panel").text
    assert "Ver las 24" in page and page.count('" hidden>') == 14


def test_few_queries_whatever_the_number_of_accounts(web_ctx):
    _sembrar(web_ctx)

    def consultas():
        n = []
        escuchar = lambda *x: n.append(1)   # noqa: E731
        with web_ctx.sesiones() as db:
            sa.event.listen(db.get_bind(), "before_cursor_execute", escuchar)
            try:
                _resumen(db)
            finally:
                sa.event.remove(db.get_bind(), "before_cursor_execute", escuchar)
        return len(n)
    antes = consultas()
    with web_ctx.sesiones() as db:
        for i in range(30):
            u = Usuario(correo=f"p{i}@x.com", creado=datetime(2026, 11, 1))
            db.add(u)
            db.flush()
            for k in range(10):
                _uso(db, u.id, DIA - timedelta(days=k), "abrir", 2)
                _uso(db, u.id, DIA - timedelta(days=k), "p:hoy")
            db.add(Plan(usuario_id=u.id, plan={}))
        db.commit()
    assert antes <= 30
    assert consultas() == antes
