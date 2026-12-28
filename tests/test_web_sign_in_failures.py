"""Sign-in failures -> one `entrada` log line (`web/sign_in_failures.py`), from the apps and from the server's own rejections."""
import json

import httpx
import pytest

from tests.test_web_apple import post as post_apple
from tests.test_web_apple import sign
from tests.test_web_app_nativa import firmar
from tests.test_web_google import activar, empezar, vuelta
from web import errores_js, sign_in_failures

GOOD = {"plataforma": "android", "metodo": "google", "paso": "proveedor", "causa": "GetCredentialCancellationException",
        "codigo": 16, "intento": 2, "app": "1.2.3"}
UA = {"user-agent": "AhiLaLlevasApp/1.4 (ios)"}


@pytest.fixture(autouse=True)
def _clean():
    errores_js._ventanas.clear()
    yield
    errores_js._ventanas.clear()


def _lines(capsys):
    out = capsys.readouterr().out
    return [n for n in (json.loads(x) for x in out.splitlines() if x.startswith("{")) if n["tubo"].get("evento") == "entrada"]


def _send(c, body):
    return c.post("/api/app/fallo", content=body if isinstance(body, bytes) else json.dumps(body))


def test_good_line(web_ctx, capsys):
    assert _send(web_ctx.cliente(), GOOD).status_code == 204
    (n,) = _lines(capsys)
    assert n["severity"] == "ERROR" and n["message"] == "entrada: a sign-in failed"
    assert n["tubo"] == {"usuario": None, "evento": "entrada", "plataforma": "android", "metodo": "google", "etapa": "proveedor",
                         "motivo": "GetCredentialCancellationException", "codigo": 16, "intento": 2, "app": "1.2.3"}


def test_bad_optional_fields_are_dropped_and_no_text_gets_through(web_ctx, capsys):
    _send(web_ctx.cliente(), {**GOOD, "codigo": "ana@example.com", "intento": 99, "app": "1.0 ana@example.com",
                              "mensaje": "secret token", "correo": "ana@example.com", "version": "v1"})
    (n,) = _lines(capsys)
    assert set(n["tubo"]) == {"usuario", "evento", "plataforma", "metodo", "etapa", "motivo"}
    assert "@" not in json.dumps(n) and "secret" not in json.dumps(n)


@pytest.mark.parametrize("change", [{"plataforma": "web"}, {"plataforma": ["ios"]}, {"metodo": "x"}, {"paso": "x"}, {"causa": None},
                                    {"causa": "ana@example.com"}, {"causa": "two words"}, {"causa": "a" * 41}])
def test_bad_required_field_logs_nothing(web_ctx, capsys, change):
    assert _send(web_ctx.cliente(), {**GOOD, **change}).status_code == 204
    assert _lines(capsys) == []


@pytest.mark.parametrize("body", [b"", b"not json", b"[1]", b"\xff\xfe", b"[" * 2000, b"x" * 5000,
                                  json.dumps({**GOOD, "pad": "a" * 3000}).encode()],
                         ids=["empty", "text", "list", "bytes", "nested", "huge", "padded"])
def test_garbage_is_204_without_a_line(web_ctx, capsys, body):
    assert _send(web_ctx.cliente(), body).status_code == 204
    assert _lines(capsys) == []


@pytest.mark.parametrize("motivo,intento,expected", [
    ("cancelled", 1, "WARNING"), ("cancelled", 2, "ERROR"), ("cancelled", None, "ERROR"), ("offline", 5, "WARNING"),
    ("limit", None, "WARNING"), ("timeout", 1, "ERROR"), ("server", 1, "ERROR"), ("invalid", 1, "ERROR"), ("IOException", 1, "ERROR")])
def test_severity(motivo, intento, expected):
    assert sign_in_failures.severity(motivo, intento) == expected


def test_rate_limit_per_sender(web_ctx, capsys):
    c = web_ctx.cliente()
    for _ in range(errores_js.POR_MINUTO + 5):
        assert _send(c, GOOD).status_code == 204
    assert len(_lines(capsys)) == errores_js.POR_MINUTO


def _web_return(web_ctx, **params):
    c = web_ctx.cliente()
    state = empezar(web_ctx, c)
    return c.get("/entrar/google/vuelta", params={"state": state, **params})


@pytest.mark.parametrize("error,motivo,level", [("access_denied", "cancelled", "WARNING"), ("server_error", "google_error", "ERROR")])
def test_google_returns_an_error(web_ctx, capsys, error, motivo, level):
    activar(web_ctx)
    assert _web_return(web_ctx, error=error).status_code == 400
    (n,) = _lines(capsys)
    assert n["severity"] == level
    assert (n["tubo"]["plataforma"], n["tubo"]["etapa"], n["tubo"]["motivo"]) == ("web", "servidor", motivo)


def test_web_verification_and_exchange_failures(web_ctx, capsys):
    activar(web_ctx, aud="other")
    assert _web_return(web_ctx, code="c").status_code == 400
    (n,) = _lines(capsys)
    assert n["severity"] == "ERROR" and (n["tubo"]["plataforma"], n["tubo"]["motivo"]) == ("web", "GoogleError")

    def down(*_):
        raise httpx.ConnectError("ana@example.com")
    web_ctx.app.state.google_canje = down
    _web_return(web_ctx, code="c")
    (n,) = _lines(capsys)
    assert n["tubo"]["motivo"] == "ConnectError" and "@" not in json.dumps(n)


def test_stale_or_missing_state_logs_nothing(web_ctx, capsys):
    activar(web_ctx)
    c = web_ctx.cliente()
    vuelta(c, "made-up")
    c.get("/entrar/google/vuelta", params={"error": "access_denied"})
    empezar(web_ctx, c)
    vuelta(c, "stale")
    c.get("/entrar/google/vuelta", params={"state": "stale", "error": "access_denied"})
    assert _lines(capsys) == []


def test_app_google_and_apple_rejections(web_ctx, capsys):
    activar(web_ctx)
    c = web_ctx.cliente()
    n = c.get("/api/app/nonce").json()["nonce"]
    r = c.post("/api/app/google", content=json.dumps({"id_token": firmar(nonce=n, aud="x"), "nonce": n}), headers=UA)
    assert r.status_code == 400
    (line,) = _lines(capsys)
    t = line["tubo"]
    assert line["severity"] == "ERROR"
    assert (t["plataforma"], t["metodo"], t["etapa"], t["motivo"], t["app"]) == ("ios", "google", "servidor", "GoogleError", "1.4")
    n = c.get("/api/app/nonce").json()["nonce"]
    assert post_apple(web_ctx, c, sign("other"), n).status_code == 400
    (line,) = _lines(capsys)
    assert (line["tubo"]["plataforma"], line["tubo"]["metodo"], line["tubo"]["motivo"]) == ("ios", "apple", "AppleError")


def test_app_requests_without_token_or_nonce_log_nothing(web_ctx, capsys):
    activar(web_ctx)
    c = web_ctx.cliente()
    for path in ("/api/app/google", "/api/app/apple"):
        for body in ("", "garbage", "{}", json.dumps({"id_token": "x", "identity_token": "x", "nonce": "made-up"})):
            assert c.post(path, content=body).status_code == 400
    assert _lines(capsys) == []
