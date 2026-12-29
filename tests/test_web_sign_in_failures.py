"""Sign-in failures -> one `entrada` log line (`web/sign_in_failures.py`), from the apps and from the server's own rejections."""
import json
import re
from pathlib import Path

import httpx
import pytest

from tests.test_web_apple import post as post_apple
from tests.test_web_apple import sign
from tests.test_web_app_nativa import firmar
from tests.test_web_google import activar, empezar, vuelta
from web import app_nativa, errores_js, sign_in_failures, sign_in_story

GOOD = {"plataforma": "android", "metodo": "google", "paso": "proveedor", "causa": "GetCredentialCancellationException",
        "codigo": 16, "intento": 2, "app": "1.2.3"}
UA = {"user-agent": "AhiLaLlevasApp/1.4 (ios)"}


@pytest.fixture(autouse=True)
def _clean():
    errores_js._ventanas.clear()
    sign_in_story._steps.clear()
    yield
    errores_js._ventanas.clear()
    sign_in_story._steps.clear()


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


@pytest.mark.parametrize("plataforma,intento,expected", [("ios", 1, "WARNING"), ("ios", 2, "WARNING"), ("ios", 20, "WARNING"), ("ios", None, "WARNING"),
                                                         ("web", 1, "WARNING"), ("android", 1, "WARNING"), ("android", 2, "ERROR")])
def test_closing_the_sheet_is_never_mailed_except_a_repeated_one_on_android(plataforma, intento, expected):
    assert sign_in_failures.severity("cancelled", intento, plataforma) == expected


@pytest.mark.parametrize("motivo,intento,expected", [
    ("offline", 5, "WARNING"),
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


# --- what the e-mail says (`web/sign_in_story.py`) ---

def _report(plataforma="ios", metodo="apple", motivo="cancelled", etapa="proveedor", **extra):
    return sign_in_story.story({"plataforma": plataforma, "metodo": metodo, "motivo": motivo, "etapa": etapa, **extra}, "nobody")


def test_closing_apple_twice_and_then_getting_in_tells_the_whole_story(web_ctx, capsys):
    c = web_ctx.cliente()
    closed = {"plataforma": "ios", "metodo": "apple", "paso": "proveedor", "causa": "cancelled", "codigo": 1001, "app": "1.1.0", "os": "27.3.1"}
    for n in (1, 2):
        c.get("/api/app/nonce")
        _send(c, {**closed, "intento": n})
    first, second = _lines(capsys)
    assert (first["severity"], second["severity"]) == ("WARNING", "WARNING")
    r = second["report"]
    assert r["title"] == "cerró la ventana de Apple, 2 veces seguidas" and "no es una falla" in r["what"]
    assert r["phone"] == "iPhone (sistema 27.3.1), app 1.1.0"
    assert r["trail"].count("tocó entrar") == 2 and r["trail"].count("se cerró la ventana") == 2 and "s después" in r["trail"]
    n = c.get("/api/app/nonce").json()["nonce"]
    assert post_apple(web_ctx, c, sign(n), n).status_code == 200
    (after,) = [x for x in map(json.loads, (y for y in capsys.readouterr().out.splitlines() if y.startswith("{")))
                if x["tubo"].get("evento") == "entrada_despues"]
    assert after["severity"] == "INFO" and after["report"]["failures"] == 2


def test_a_server_rejection_says_where_in_the_code_and_never_the_exception_message(web_ctx, capsys):
    activar(web_ctx)
    c = web_ctx.cliente()
    n = c.get("/api/app/nonce").json()["nonce"]
    assert post_apple(web_ctx, c, sign("other"), n).status_code == 400
    (line,) = _lines(capsys)
    assert "nonce distinto" in line["report"]["what"]
    assert "apple.py:" in line["report"]["where"] and "verify_identity_token" in line["report"]["where"]
    try:
        try:
            raise ValueError("ana@example.com")
        except ValueError as e:
            raise RuntimeError("ana@example.com " + str(e))
    except RuntimeError as e:
        text = json.dumps(sign_in_story.story({"plataforma": "ios", "metodo": "apple", "motivo": "RuntimeError", "etapa": "servidor"}, "nobody", e))
    assert "RuntimeError" in text and "ValueError" in text and "@" not in text


def test_a_proven_identity_without_a_usable_account_is_reported(web_ctx, capsys, monkeypatch):
    monkeypatch.setattr("web.apple.user_from_apple", lambda *a, **k: None)
    c = web_ctx.cliente()
    n = c.get("/api/app/nonce").json()["nonce"]
    assert post_apple(web_ctx, c, sign(n), n).status_code == 400
    (line,) = _lines(capsys)
    assert line["severity"] == "ERROR" and line["tubo"]["motivo"] == "no_account" and "otra cuenta" in line["report"]["what"]


def test_every_known_reason_has_its_own_words_and_an_unknown_one_says_so():
    texts = {_report(motivo=m, codigo=1000)["what"] for m in
             ("cancelled", "unknown", "timeout", "server", "invalid", "expired", "no_token", "no_presenter", "no_account", "NoCredentialException")}
    assert len(texts) == 10
    odd = _report(plataforma="android", metodo="google", motivo="SomethingNew", codigo=7)
    assert "SomethingNew (código 7)" in odd["title"] and "Claude" in odd["next"]
    assert "Android también" in _report(plataforma="android", metodo="google")["what"]
    assert _report(motivo="unknown", inner_domain="AKAuthenticationError", inner_code=-7026)["where"] == "AKAuthenticationError -7026"


def test_trail_forgets_after_a_while_and_stays_short():
    for i in range(40):
        sign_in_story.note("phone", "asked", lambda i=i: 1000.0 + i)
    assert sign_in_story.trail("phone", lambda: 1040.0).count("tocó") == sign_in_story.MAX_STEPS
    assert sign_in_story.trail("phone", lambda: 1040.0 + sign_in_story.KEEP_SECONDS) == ""


def test_the_alert_reads_fields_that_exist():
    policy = json.loads((Path(__file__).resolve().parents[1] / "infra" / "sign_in_alert.json").read_text())
    labels = policy["conditions"][0]["conditionMatchedLog"]["labelExtractors"]
    doc = policy["documentation"]
    assert set(re.findall(r"extracted_label\.(\w+)", doc["content"] + doc["subject"])) == set(labels)
    assert {v.removeprefix("EXTRACT(jsonPayload.report.").rstrip(")") for v in labels.values()} == set(_report())


def _late_apple(ctx, c, minutes):
    """Ask for a nonce, stay `minutes` in Apple's sheet and come back; when refused, the app reports it as `invalid`."""
    nonce = c.get("/api/app/nonce", headers=UA).json()["nonce"]
    app_nativa._nonces[nonce] -= minutes * 60
    r = post_apple(ctx, c, sign(nonce), nonce)
    if r.status_code == 400:
        _send(c, {"plataforma": "ios", "metodo": "apple", "paso": "servidor", "causa": "invalid", "intento": 1, "app": "1.1.0"})
    return r.status_code


def test_coming_back_within_half_an_hour_still_signs_in(web_ctx, capsys):
    assert _late_apple(web_ctx, web_ctx.cliente(), 29) == 200
    assert _lines(capsys) == []


def test_coming_back_too_late_is_never_mailed(web_ctx, capsys):
    assert _late_apple(web_ctx, web_ctx.cliente(), 31) == 400
    (n,) = _lines(capsys)
    assert (n["severity"], n["tubo"]["motivo"]) == ("WARNING", "expired")
    assert "caducado" in n["report"]["trail"]


def test_any_other_refusal_is_still_mailed(web_ctx, capsys):
    _send(web_ctx.cliente(), {"plataforma": "ios", "metodo": "apple", "paso": "servidor", "causa": "invalid", "intento": 1, "app": "1.1.0"})
    (n,) = _lines(capsys)
    assert (n["severity"], n["tubo"]["motivo"]) == ("ERROR", "invalid")


@pytest.mark.parametrize("method,cause,code,word", [("google", "google_error", 1, "Acceso guiado"), ("apple", "unknown", 1000, "sesión iniciada")])
def test_an_instant_failure_tells_what_is_sure_and_what_is_likely(web_ctx, capsys, method, cause, code, word):
    c = web_ctx.cliente()
    c.get("/api/app/nonce", headers=UA)
    _send(c, {"plataforma": "ios", "metodo": method, "paso": "proveedor", "causa": cause, "codigo": code, "intento": 1, "app": "1.1.0"})
    (n,) = _lines(capsys)
    what, following = n["report"]["what"], n["report"]["next"]
    assert n["severity"] == "ERROR" and what.startswith("Seguro: falló en menos de 2 segundos")
    assert word in what.split("Probable:")[1] and "revisión automática de Apple" in following


def test_a_slow_google_error_does_not_blame_the_window(web_ctx, capsys):
    _send(web_ctx.cliente(), {"plataforma": "ios", "metodo": "google", "paso": "proveedor", "causa": "google_error", "codigo": 1, "intento": 1})
    (n,) = _lines(capsys)
    assert "Acceso guiado" not in n["report"]["what"] and "Todavía no tenemos" not in n["report"]["what"]
