"""Sign in with Apple never asks for a name or e-mail (App Store guideline 4), and the terms box ticked in the app (`reglas`)."""
import json

from sqlalchemy import select

from tests.ayudas import codigo_de, crear_usuario, entrar, post
from tests.test_web_apple import JWK, fresh, sign
from tests.test_web_apple_web import post as apple_post, setup as apple_setup, start as apple_start, token as apple_token
from tests.test_web_cuenta_nueva import UA, responder
from web import auth, grupos, perfil, reglas_uso
from web.modelos import RegistroPendiente, Usuario

RELAY = "xk3q9zt7@privaterelay.appleid.com"


def apple_app(ctx, cl, email=RELAY, sub="001.apple.sub", **extra):
    ctx.app.state.apple_jwks = lambda: {"keys": [JWK]}
    n = fresh(cl)
    return cl.post("/api/app/apple", content=json.dumps({"identity_token": sign(n, email=email, sub=sub), "nonce": n, **extra}), headers=UA)


def account(ctx, email=RELAY):
    with ctx.sesiones() as db:
        return auth.buscar_por_correo(db, email)


def finish_parked(ctx, cl, answer):
    """What the app's WebView does with `estado: nuevo`: its cookie, then «Sí, soy nuevo»."""
    cl.cookies.set("registro_nuevo", answer["cookie"]["value"], domain="ahilallevas.test")
    r = responder(cl, answer["url"], "crear")
    assert r.status_code == 303
    return r


def test_name_from_apple_is_kept_and_cleaned(web_ctx):
    cl = web_ctx.cliente()
    assert apple_app(web_ctx, cl, nombre="Ana\u200b\nMaría", apellido="López").status_code == 200
    u = account(web_ctx)
    assert (u.nombre, u.apellido, u.usuario) == ("Ana María", "López", "ana.lopez")


def test_name_survives_the_first_time_question(web_ctx):
    cl = web_ctx.cliente()
    answer = apple_app(web_ctx, cl, nombre="Ana", apellido="López", nuevo_ok=True).json()
    assert answer["estado"] == "nuevo" and account(web_ctx) is None
    finish_parked(web_ctx, cl, answer)
    u = account(web_ctx)
    assert (u.nombre, u.apellido, u.usuario) == ("Ana", "López", "ana.lopez")


def test_name_fills_only_what_is_empty(web_ctx):
    uid = crear_usuario(web_ctx, "ya@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).apellido = None
        db.commit()
    apple_app(web_ctx, web_ctx.cliente(), email="ya@x.com", nombre="Otro", apellido="Gongora")
    u = account(web_ctx, "ya@x.com")
    assert (u.nombre, u.apellido) == ("Ana", "Gongora")


def test_name_that_is_not_text_is_ignored(web_ctx):
    assert apple_app(web_ctx, web_ctx.cliente(), nombre={"a": 1}, apellido=7).status_code == 200
    u = account(web_ctx)
    assert u.nombre is None and u.apellido is None


def test_without_a_name_nothing_shows_the_email(web_ctx):
    apple_app(web_ctx, web_ctx.cliente())
    u = account(web_ctx)
    assert "xk3q" not in u.usuario and u.usuario.startswith("corredor")
    assert grupos.nombre_de(u) == f"@{u.usuario}"
    assert perfil.iniciales(u) == "C" and grupos.iniciales(grupos.nombre_de(u)) == "C"


def test_a_real_email_does_not_make_the_handle_either(web_ctx):
    apple_app(web_ctx, web_ctx.cliente(), email="secreta.persona@x.com")
    assert account(web_ctx, "secreta.persona@x.com").usuario.startswith("corredor")


def test_first_profile_screen_asks_only_for_the_notice(web_ctx):
    cl = web_ctx.cliente()
    cl.cookies.set(auth.COOKIE_SESION, apple_app(web_ctx, cl).json()["sesion"], domain="ahilallevas.test")
    html = cl.get("/perfil").text
    assert 'name="acepto"' in html
    for field in ('name="nombre"', 'name="apellido"', 'name="usuario"', 'name="foto"'):
        assert field not in html
    assert post(cl, "/perfil").status_code == 400   # the box is still required
    r = post(cl, "/perfil", acepto="on")
    assert r.status_code == 303 and r.headers["location"] == "/instalar?siguiente=/"
    later = cl.get("/perfil").text
    assert 'name="nombre"' in later and 'name="apellido"' in later and 'name="usuario"' in later
    r = post(cl, "/perfil", nombre="", apellido="", usuario=account(web_ctx).usuario)
    assert r.status_code == 303 and account(web_ctx).nombre is None
    assert post(cl, "/grupos/nuevo", nombre="Trotones").status_code == 303   # no name needed to make a group


def test_an_old_nameless_apple_account_drops_its_email_handle(web_ctx):
    uid = crear_usuario(web_ctx, "vieja.persona@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.apple_sub, u.usuario, u.nombre, u.apellido = "s.old", "vieja.persona", None, None
        db.commit()
    cl = web_ctx.cliente()
    entrar(web_ctx, cl, "vieja.persona@x.com")
    assert post(cl, "/perfil", acepto="on").status_code == 303
    assert account(web_ctx, "vieja.persona@x.com").usuario.startswith("corredor")


def test_web_flow_reads_apples_user_field(web_ctx):
    apple_setup(web_ctx)
    cl = web_ctx.cliente()
    state, nonce = apple_start(web_ctx, cl)
    user = json.dumps({"name": {"firstName": "Ana", "lastName": "López"}, "email": RELAY})
    r = apple_post(cl, state, apple_token(nonce, sub="web.sub", email=RELAY), user=user)
    url = cl.get(r.headers["location"]).headers["location"]
    responder(cl, url, "crear")
    assert (account(web_ctx).nombre, account(web_ctx).apellido) == ("Ana", "López")


def test_web_flow_survives_a_broken_user_field(web_ctx):
    apple_setup(web_ctx)
    for n, user in enumerate(("not json", "[1]", '{"name": "x"}', '{"name": {"firstName": 5}}')):
        cl = web_ctx.cliente()
        state, nonce = apple_start(web_ctx, cl)
        r = apple_post(cl, state, apple_token(nonce, sub=f"s{n}", email=f"b{n}@x.com"), user=user)
        assert cl.get(r.headers["location"]).headers["location"].startswith("/cuenta/nueva/")


# --- reglas: true ---

def accepted(ctx, email=RELAY):
    return account(ctx, email).reglas_version == reglas_uso.VERSION


def test_reglas_recorded_for_a_direct_apple_sign_in(web_ctx):
    apple_app(web_ctx, web_ctx.cliente(), reglas=True)
    assert accepted(web_ctx)


def test_reglas_parked_and_recorded_on_creation(web_ctx):
    cl = web_ctx.cliente()
    answer = apple_app(web_ctx, cl, nuevo_ok=True, reglas=True).json()
    finish_parked(web_ctx, cl, answer)
    assert accepted(web_ctx)


def test_without_reglas_nothing_is_recorded(web_ctx):
    cl = web_ctx.cliente()
    finish_parked(web_ctx, cl, apple_app(web_ctx, cl, nuevo_ok=True).json())
    assert account(web_ctx).reglas_aceptadas is None


def test_reglas_with_emailed_code_only_after_the_right_code(web_ctx):
    crear_usuario(web_ctx, "ya@x.com")
    cl = web_ctx.cliente()
    cl.post("/api/app/codigo", content=json.dumps({"correo": "ya@x.com"}))
    good = codigo_de(web_ctx)
    bad = "000000" if good != "000000" else "111111"
    assert cl.post("/api/app/entrar", content=json.dumps({"correo": "ya@x.com", "codigo": bad, "reglas": True})).status_code != 200
    assert account(web_ctx, "ya@x.com").reglas_aceptadas is None
    assert cl.post("/api/app/entrar", content=json.dumps({"correo": "ya@x.com", "codigo": good, "reglas": True})).status_code == 200
    assert accepted(web_ctx, "ya@x.com")


def test_reglas_with_emailed_code_for_a_new_address(web_ctx):
    cl = web_ctx.cliente()
    cl.post("/api/app/codigo", content=json.dumps({"correo": "n@x.com", "nuevo_ok": True}))
    answer = cl.post("/api/app/entrar", content=json.dumps({"correo": "n@x.com", "codigo": codigo_de(web_ctx), "nuevo_ok": True, "reglas": True})).json()
    with web_ctx.sesiones() as db:
        assert db.scalar(select(RegistroPendiente.reglas)) is True
    finish_parked(web_ctx, cl, answer)
    assert accepted(web_ctx, "n@x.com")
