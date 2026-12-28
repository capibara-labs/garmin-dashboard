"""Requests that need no data (bots, unknown paths, static files, robots, `/` without a cookie) never open a database connection."""
import pytest
from sqlalchemy import event

RUTAS = ["/wp-admin/setup-config.php", "/xmlrpc.php", "/.env", "/cualquier/cosa/rara", "/robots.txt", "/sitemap.xml",
         "/estaticos/no-existe.css", "/.git/config", "/", "/entrar", "/favicon.ico"]


@pytest.mark.parametrize("ruta", RUTAS)
@pytest.mark.parametrize("reglas", [False, True])
def test_no_database_connection(web_ctx, ruta, reglas):
    web_ctx.settings.exigir_reglas = reglas   # the production setting too: the rules middleware must not read anything for strangers
    cl = web_ctx.cliente()
    conexiones = []
    event.listen(web_ctx.motor, "checkout", lambda *a: conexiones.append(ruta))
    r = cl.get(ruta, headers={"accept-language": "en"})
    assert r.status_code in (200, 303, 404), r.status_code
    assert conexiones == [], f"{ruta} opened {len(conexiones)} connection(s)"


def test_unknown_path_is_404_as_before(web_ctx):
    assert web_ctx.cliente().get("/wp-admin/x.php").status_code == 404
    assert web_ctx.cliente().get("/.env").status_code == 404


def test_the_counter_does_see_a_real_connection(web_ctx):
    """Guards the test above: a page that reads the database does fire the event."""
    conexiones = []
    event.listen(web_ctx.motor, "checkout", lambda *a: conexiones.append(1))
    web_ctx.cliente().get("/grupos", headers={"cookie": "sesion=abc"})
    assert conexiones


@pytest.mark.parametrize("metodo,ruta", [("post", "/xmlrpc.php"), ("post", "/wp-login.php"), ("head", "/"), ("get", "/index.php?a=1")])
def test_other_methods_of_bots_do_not_connect_either(web_ctx, metodo, ruta):
    conexiones = []
    event.listen(web_ctx.motor, "checkout", lambda *a: conexiones.append(1))
    getattr(web_ctx.cliente(), metodo)(ruta)
    assert conexiones == []
