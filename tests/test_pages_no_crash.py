"""Pages that ended in a server error (found by the security sweep of 2026-12-27)."""
from ayudas import csrf_de, sesion_grupos


def test_connections_without_a_session_go_to_the_login(web_ctx):
    cl = web_ctx.cliente()
    r = cl.get("/conexiones", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/entrar"
    r = cl.post("/conexiones/999/revocar", data={"csrf": csrf_de(cl.get("/entrar").text)}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/entrar"


def test_a_wrong_email_for_the_coach_shows_the_error(web_ctx):
    cl = sesion_grupos(web_ctx, "ana@x.com")
    r = cl.post("/coach/dar", data={"csrf": csrf_de(cl.get("/coach").text), "correo": "not-an-email"})
    assert r.status_code == 400 and "/coach/dar" in r.text
