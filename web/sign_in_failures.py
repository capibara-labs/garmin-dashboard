"""Sign-in failures, one JSON line each in Cloud Logging (event `entrada`); a log alert e-mails the `ERROR` ones.

`POST /api/app/fallo` is what the apps report (no session, no CSRF, body <= 2 KB, rate limited per IP, always 204, never raises).
`report` also serves the server's own rejections (`web/google.py`, `web/app_nativa.py`). Only closed words and numbers get through
(`registro.CAMPOS`): never e-mails, tokens, nonces or exception messages. Each line also carries `report`: the explanation the
e-mail shows (`web/sign_in_story.py`; the alert is `infra/sign_in_alert.json`).

Query:  gcloud logging read 'jsonPayload.tubo.evento="entrada"'
"""
import json
import re

from fastapi import APIRouter, Request
from fastapi.responses import Response

from . import auth, registro, sign_in_story
from .deps import cuerpo

router = APIRouter()
MAX_BODY = 2048
_APP_UA = re.compile(r"AhiLaLlevasApp/([0-9.]{1,11})(?: \((android|ios)\))?")


def severity(motivo: str, intento, plataforma: str = "") -> str:
    """Closing the sheet is the person's choice: never an e-mail, however many times. Only Android's second one in a row is, because
    Android also says «cancelled» when Google refuses the app. Offline, over the limit and coming back too late are expected; everything else is mailed."""
    if motivo in ("offline", "limit", "expired") or (motivo == "cancelled" and (plataforma != "android" or intento == 1)):
        return "WARNING"
    return "ERROR"


def report(request: Request, fields: dict, error: BaseException | None = None) -> None:
    """Log one failure, unless a required field is missing or bad, or this sender is over the limit. Never raises."""
    try:
        from .errores_js import dentro_del_tope   # here: at module level it closes an import cycle through `sitio`
        clean = registro.limpiar(fields)
        if not {"plataforma", "metodo", "etapa", "motivo"} <= clean.keys() or not dentro_del_tope("f:" + auth.ip_de(request)):
            return
        sender = auth.ip_de(request)
        if clean["etapa"] == "servidor" and clean["motivo"] == "invalid" and sign_in_story.just_expired(sender):
            clean["motivo"] = "expired"   # the app only knows we said no; `expired` already noted the step
        else:
            sign_in_story.note(sender, "cancelled" if clean["motivo"] == "cancelled" else "failed")
        registro.renglon(severity(clean["motivo"], clean.get("intento"), clean["plataforma"]), "entrada: a sign-in failed", None, clean,
                         {"event_name": "entrada"}, sign_in_story.story(clean, sender, error))
    except Exception:   # noqa: BLE001  logging never breaks a sign-in
        pass


def step(request: Request, name: str) -> None:
    """A step that went well (`asked`, `signed_in`, `first_time`). After failures, one INFO line says how it ended. Never raises."""
    try:
        sender = auth.ip_de(request)
        failures = sign_in_story.failures_before(sender) if name != "asked" else 0
        sign_in_story.note(sender, name)
        if failures:
            registro.renglon("INFO", "entrada: it worked after failing", None, None, {"event_name": "entrada_despues"},
                             {"failures": failures, "trail": sign_in_story.trail(sender)})
    except Exception:   # noqa: BLE001  logging never breaks a sign-in
        pass


def expired(request: Request) -> None:
    """The person finished with Apple or Google after the limit. Only noted: the app's own report of it gets logged. Never raises."""
    try:
        sign_in_story.note(auth.ip_de(request), "expired")
    except Exception:   # noqa: BLE001  logging never breaks a sign-in
        pass


def rejected(request: Request, metodo: str, motivo: str, plataforma: str = "", error: BaseException | None = None, **extra) -> None:
    """The server refused a sign-in (`error`: the exception, only for its class and code lines). Without `plataforma` (app endpoints), it and the app version come from the app's User-Agent."""
    ua = _APP_UA.search(request.headers.get("user-agent", ""))
    if not plataforma:
        plataforma = (ua and ua[2]) or ("ios" if metodo == "apple" else "android")
    report(request, {"plataforma": plataforma, "metodo": metodo, "etapa": "servidor", "motivo": motivo,
                     "app": ua[1] if ua else None, **extra}, error)


@router.post("/api/app/fallo", status_code=204)
def app_failure(request: Request):
    try:
        length = request.headers.get("content-length")
        if length is None or not length.isdigit() or int(length) <= MAX_BODY:
            raw = cuerpo(request)
            d = json.loads(raw) if len(raw) <= MAX_BODY else None
            if isinstance(d, dict) and d.get("plataforma") in ("android", "ios"):   # `web` is only ours
                report(request, {"plataforma": d["plataforma"], "metodo": d.get("metodo"), "etapa": d.get("paso"),
                                 "motivo": d.get("causa"), "codigo": d.get("codigo"), "intento": d.get("intento"),
                                 "app": d.get("app"), "os": d.get("os"), "inner_domain": d.get("inner_domain"),
                                 "inner_code": d.get("inner_code")})
    except Exception:   # noqa: BLE001  always 204
        pass
    return Response(status_code=204)
