"""Sign-in failures, one JSON line each in Cloud Logging (event `entrada`); a log alert e-mails the `ERROR` ones.

`POST /api/app/fallo` is what the apps report (no session, no CSRF, body <= 2 KB, rate limited per IP, always 204, never raises).
`report` also serves the server's own rejections (`web/google.py`, `web/app_nativa.py`). Only closed words and numbers get through
(`registro.CAMPOS`): never e-mails, tokens, nonces or exception messages.

Query:  gcloud logging read 'jsonPayload.tubo.evento="entrada"'
"""
import json
import re

from fastapi import APIRouter, Request
from fastapi.responses import Response

from . import auth, registro
from .deps import cuerpo

router = APIRouter()
MAX_BODY = 2048
_APP_UA = re.compile(r"AhiLaLlevasApp/([0-9.]{1,11})(?: \((android|ios)\))?")


def severity(motivo: str, intento) -> str:
    """A person may close the sheet once, and being offline or over the limit is expected; everything else sends the e-mail."""
    if motivo in ("offline", "limit") or (motivo == "cancelled" and intento == 1):
        return "WARNING"
    return "ERROR"


def report(request: Request, fields: dict) -> None:
    """Log one failure, unless a required field is missing or bad, or this sender is over the limit. Never raises."""
    try:
        from .errores_js import dentro_del_tope   # here: at module level it closes an import cycle through `sitio`
        clean = registro.limpiar(fields)
        if not {"plataforma", "metodo", "etapa", "motivo"} <= clean.keys() or not dentro_del_tope("f:" + auth.ip_de(request)):
            return
        registro.renglon(severity(clean["motivo"], clean.get("intento")), "entrada: a sign-in failed", None, clean,
                         {"event_name": "entrada"})
    except Exception:   # noqa: BLE001  logging never breaks a sign-in
        pass


def rejected(request: Request, metodo: str, motivo: str, plataforma: str = "", **extra) -> None:
    """The server refused a sign-in. Without `plataforma` (app endpoints), it and the app version come from the app's User-Agent."""
    ua = _APP_UA.search(request.headers.get("user-agent", ""))
    if not plataforma:
        plataforma = (ua and ua[2]) or ("ios" if metodo == "apple" else "android")
    report(request, {"plataforma": plataforma, "metodo": metodo, "etapa": "servidor", "motivo": motivo,
                     "app": ua[1] if ua else None, **extra})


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
                                 "app": d.get("app")})
    except Exception:   # noqa: BLE001  always 204
        pass
    return Response(status_code=204)
