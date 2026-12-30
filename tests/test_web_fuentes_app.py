"""The «Connect your watch» row of Ajustes: only for the signed-in person inside the Android app (UA marker or `ahi_app` cookie)."""

from ayudas import con_ajustes, sesion

APP_UA = {"user-agent": "Mozilla/5.0 AhiLaLlevasApp/1.0 (android)"}


def test_fila_solo_dentro_de_la_app(ctx):
    cl, uid = sesion(ctx)
    con_ajustes(ctx, uid)
    assert "fuentes-fila" not in cl.get("/ajustes").text                      # plain browser
    h = cl.get("/ajustes", headers=APP_UA).text                               # app UA
    assert 'id="fuentes-fila"' in h and "Revisar o conectar tu reloj" in h and "fuentes_app.js" in h
    cl.cookies.set("ahi_app", "android/1.0")
    assert 'id="fuentes-fila"' in cl.get("/ajustes").text                     # app cookie (service worker fetches)
    cl.cookies.set("ahi_app", "otra-cosa")
    assert "fuentes-fila" not in cl.get("/ajustes").text


def test_fila_tambien_sin_plan_y_sin_pistas_en_el_navegador(ctx):
    cl, uid = sesion(ctx)
    h = cl.get("/ajustes", headers=APP_UA).text   # no config saved: the no-plan page
    assert 'id="fuentes-fila"' in h
    assert "fuentes-fila" not in cl.get("/ajustes").text


def test_first_settings_screen_has_the_watch_row_only_in_the_app(ctx):
    cl, _ = sesion(ctx)
    assert "fuentes-fila" not in cl.get("/ajustes/inicio").text
    h = cl.get("/ajustes/inicio", headers=APP_UA).text
    assert 'id="fuentes-fila"' in h and "Conecta tus apps y relojes" in h and 'name="f-reloj"' in h and "fuentes_app.js" in h


def test_settings_end_with_the_app_version_only_in_the_app(ctx):
    cl, _ = sesion(ctx)
    assert "aj-version" not in cl.get("/ajustes/inicio").text
    for agent, shown in (("AhiLaLlevasApp/1.3.0 (android)", "Versión 1.3.0<"), ("AhiLaLlevasApp/1.1.0 (ios) build/26", "Versión 1.1.0 (26)<")):
        assert shown in cl.get("/ajustes/inicio", headers={"user-agent": f"Mozilla/5.0 {agent}"}).text
    assert "aj-version" not in cl.get("/ajustes/inicio", headers={"user-agent": "AhiLaLlevasApp/<b>"}).text
    cl.cookies.set("ahi_app", "android/1.2.0")
    assert "Versión 1.2.0<" in cl.get("/ajustes/inicio").text
