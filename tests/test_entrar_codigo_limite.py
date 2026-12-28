"""Guessing sign-in codes is limited per IP and per account per day."""
from fastapi.testclient import TestClient

from web import auth
from ayudas import codigo_de, con_codigo, crear_usuario, entrar, post


def test_code_guesses_are_limited_per_ip(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    cl = TestClient(web_ctx.app, base_url="https://ahilallevas.test")
    post(cl, "/entrar", correo="a@x.com")
    codes = [con_codigo(cl, "a@x.com", "000000").status_code for _ in range(auth.CODIGOS_POR_IP + 2)]
    assert set(codes[:auth.CODIGOS_POR_IP]) == {400} and codes[auth.CODIGOS_POR_IP:] == [429, 429]


def test_codes_issued_per_account_are_capped_per_day(web_ctx):
    from datetime import timedelta

    from web.modelos import CodigoLogin, Usuario, ahora
    crear_usuario(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).one()
        for i in range(auth.CODIGOS_POR_DIA):   # spread over the day, so the hourly limit is not what stops it
            db.add(CodigoLogin(usuario_id=u.id, codigo_hash=f"h{i}", expira=ahora(), creada=ahora() - timedelta(hours=2 + i % 20)))
        db.commit()
        assert auth.crear_codigo(db, "k", u) is None
        db.query(CodigoLogin).delete()
        db.commit()
        assert auth.crear_codigo(db, "k", u) is not None


def _browser(ctx):
    return TestClient(ctx.app, base_url="https://ahilallevas.test")


def test_a_stranger_can_neither_replace_nor_spend_the_code_of_who_is_signing_in(web_ctx):
    """Security sweep (2026-12-27): knowing the email was enough to keep somebody out."""
    crear_usuario(web_ctx, "a@x.com")
    owner, stranger, no_cookie = _browser(web_ctx), _browser(web_ctx), _browser(web_ctx)
    post(owner, "/entrar", correo="a@x.com")
    code = codigo_de(web_ctx)
    post(stranger, "/entrar", correo="a@x.com")   # a newer code for the same account
    for cl in (stranger, no_cookie):
        for _ in range(auth.INTENTOS_CODIGO + 1):
            assert con_codigo(cl, "a@x.com", "000000").status_code == 400
    assert con_codigo(owner, "a@x.com", code).status_code == 200 and owner.cookies.get(auth.COOKIE_SESION)


def test_guesses_stay_bounded_per_code_from_the_owner_browser_and_from_the_rest(web_ctx):
    from web.modelos import CodigoLogin
    crear_usuario(web_ctx, "a@x.com")
    owner, other = _browser(web_ctx), _browser(web_ctx)
    post(owner, "/entrar", correo="a@x.com")
    code = codigo_de(web_ctx)
    for cl in (owner, other):
        for _ in range(auth.INTENTOS_CODIGO):
            con_codigo(cl, "a@x.com", "000000")
        assert con_codigo(cl, "a@x.com", code).status_code == 400   # spent, even with the right one
    with web_ctx.sesiones() as db:
        c = db.query(CodigoLogin).one()
        assert (c.intentos, c.intentos_ajenos) == (auth.INTENTOS_CODIGO, auth.INTENTOS_AJENOS)


def test_the_email_can_be_opened_in_another_browser(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    post(_browser(web_ctx), "/entrar", correo="a@x.com")
    cl = _browser(web_ctx)
    assert con_codigo(cl, "a@x.com", codigo_de(web_ctx)).status_code == 200 and cl.cookies.get(auth.COOKIE_SESION)


def test_a_browser_that_already_signed_in_keeps_its_own_count_of_codes(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    owner, stranger = _browser(web_ctx), _browser(web_ctx)
    entrar(web_ctx, owner, "a@x.com")
    owner.cookies.delete(auth.COOKIE_SESION)
    owner.headers["X-Forwarded-For"] = "203.0.113.7"   # the owner is at home, the stranger somewhere else
    for _ in range(auth.LIGAS_POR_HORA + 1):
        post(stranger, "/entrar", correo="a@x.com")
    sent = len(web_ctx.enviados)
    post(stranger, "/entrar", correo="a@x.com")
    assert len(web_ctx.enviados) == sent   # the account's hour is used up for a stranger
    entrar(web_ctx, owner, "a@x.com")
    assert len(web_ctx.enviados) == sent + 1


def test_the_native_app_is_protected_by_the_mark_it_sends(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    phone, stranger = _browser(web_ctx), _browser(web_ctx)
    mine, other = {"correo": "a@x.com", "navegador": "m" * 36}, {"correo": "a@x.com", "navegador": "o" * 36}
    assert phone.post("/api/app/codigo", json=mine).status_code == 200
    code = codigo_de(web_ctx)
    for body in (other, {"correo": "a@x.com"}):   # another phone, and an old app without a mark
        stranger.post("/api/app/codigo", json=body)
        for _ in range(auth.INTENTOS_CODIGO + 1):
            assert stranger.post("/api/app/entrar", json={**body, "codigo": "000000"}).status_code == 400
    assert phone.post("/api/app/entrar", json={**mine, "codigo": code}).json()["sesion"]


def test_an_old_app_without_a_mark_still_signs_in(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    cl = _browser(web_ctx)
    for mark in ({}, {"navegador": 7}, {"navegador": "short"}):
        cl.post("/api/app/codigo", json={"correo": "a@x.com", **mark})
        assert cl.post("/api/app/entrar", json={"correo": "a@x.com", "codigo": codigo_de(web_ctx), **mark}).json()["sesion"]
