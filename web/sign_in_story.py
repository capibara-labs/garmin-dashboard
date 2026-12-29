"""What a sign-in failure means, in plain Spanish, for the e-mail Pedro gets (`web/sign_in_failures.py` logs it, a log alert mails it).

- `note` / `trail`: the last sign-in steps from the same connection, in memory only (one server copy) and for 45 minutes.
- `where`: the code lines an exception went through. Never its message: only the ones written in our own code get through.
- `story`: the four texts of the e-mail (title, what, next, trail) plus `where`.
Nothing here holds e-mails, tokens, names or addresses; the texts are ours and every variable part is a closed word or a number.
"""
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

KEEP_SECONDS = 45 * 60   # longer than a sign-in may take (`app_nativa.NONCE_SEGUNDOS`)
MAX_STEPS = 8
EXPIRED_REPORT_SECONDS = 60   # the app reports the refusal right after getting it
MAX_SENDERS = 2000
MAX_FRAMES = 6
ZONE = ZoneInfo("America/Mexico_City")   # the reader's clock
STEPS = {
    "asked": "tocó entrar con Apple o Google",
    "failed": "falló",
    "expired": "terminó, pero el intento ya había caducado",
    "cancelled": "se cerró la ventana sin terminar",
    "signed_in": "entró bien",
    "first_time": "Apple o Google sí respondió; le preguntamos si es su primera vez",
}
OUR_MESSAGES = {   # raised by us in `web/apple.py` and `web/google.py`
    "unknown key": "la llave con que viene firmada la respuesta no está entre las publicadas",
    "llave desconocida": "la llave con que viene firmada la respuesta no está entre las publicadas",
    "nonce": "la respuesta no corresponde a este intento (nonce distinto)",
    "iss": "la respuesta no viene de Google",
    "correo sin verificar": "la cuenta de Google no tiene el correo verificado",
}
METHODS = {"apple": "Apple", "google": "Google", "correo": "correo"}
PLACES = {"ios": "iPhone", "android": "Android", "web": "la página web"}

_lock = threading.Lock()
_steps: dict[str, list[tuple[float, str]]] = {}


def note(sender: str, step: str, clock=time.time) -> None:
    """Remember one step of this sender."""
    now = clock()
    with _lock:
        if len(_steps) >= MAX_SENDERS and sender not in _steps:
            for key in [k for k, v in _steps.items() if v[-1][0] < now - KEEP_SECONDS]:
                del _steps[key]
            if len(_steps) >= MAX_SENDERS:
                _steps.clear()
        recent = [s for s in _steps.get(sender, ()) if s[0] > now - KEEP_SECONDS]
        _steps[sender] = [*recent, (now, step)][-MAX_STEPS:]


def failures_before(sender: str, clock=time.time) -> int:
    """Failed or cancelled tries of this sender since its last good one."""
    count = 0
    with _lock:
        for at, step in reversed(_steps.get(sender, ())):
            if step in ("signed_in", "first_time") or at <= clock() - KEEP_SECONDS:
                break
            count += step in ("failed", "cancelled", "expired")
    return count


def just_expired(sender: str, clock=time.time) -> bool:
    """Was this sender's last step, moments ago, a try that came back too late?"""
    with _lock:
        steps = _steps.get(sender)
        return bool(steps) and steps[-1][1] == "expired" and steps[-1][0] > clock() - EXPIRED_REPORT_SECONDS


def trail(sender: str, clock=time.time) -> str:
    """«11:27:36 tocó entrar... → 11:27:41 se cerró la ventana... (5 s después)»."""
    with _lock:
        steps = [s for s in _steps.get(sender, ()) if s[0] > clock() - KEEP_SECONDS]
    out, previous = [], None
    for at, step in steps:
        gap = "" if previous is None else f" ({round(at - previous)} s después)"
        out.append(f"{datetime.fromtimestamp(at, ZONE):%H:%M:%S} {STEPS[step]}{gap}")
        previous = at
    return " → ".join(out)


def where(error: BaseException | None) -> str:
    """Exception class, the class that caused it, and its last code lines: «AppleError ← ExpiredSignatureError · app_nativa.py:206
    entrar_apple > apple.py:69 verify_identity_token»."""
    if error is None:
        return ""
    names = type(error).__name__
    cause = error.__cause__ or error.__context__
    if cause is not None:
        names += f" ← {type(cause).__name__}"
    frames = traceback.extract_tb(error.__traceback__)[-MAX_FRAMES:]
    return f"{names} · " + " > ".join(f"{Path(f.filename).name}:{f.lineno} {f.name}" for f in frames)


def _meaning(f: dict, error: BaseException | None) -> tuple[str, str, str]:
    """(title, what happened, what to do) of one cleaned failure."""
    method, reason, code = METHODS[f["metodo"]], f["motivo"], f.get("codigo")
    place = PLACES[f["plataforma"]]
    tries = f.get("intento") or 1
    if reason == "cancelled":
        times = "" if tries == 1 else f", {tries} veces seguidas"
        if f["plataforma"] == "android":
            return (f"se cerró la ventana de {method}{times}",
                    f"La ventana de {method} se cerró sin elegir cuenta{times}. Puede ser que la persona la cerró, pero Android también "
                    "avisa así cuando Google rechaza la app.",
                    "Si le pasa a varias personas, revisa en Google Cloud las firmas de la app y la pantalla de consentimiento.")
        return (f"cerró la ventana de {method}{times}",
                f"La persona cerró la ventana de {method} sin terminar{times}. {method} avisó que fue una cancelación: no es una falla de la app.",
                "Nada, salvo que la persona diga que no la cerró.")
    if f["metodo"] == "apple" and reason == "unknown":
        return ("el iPhone no pudo abrir Entrar con Apple (error 1000)",
                "El iPhone contestó «error desconocido» (1000) antes de llegar a nuestro servidor. Lo más común: ese iPhone no tiene una cuenta "
                "de Apple con sesión iniciada, o le falta la verificación en dos pasos. También pasa en iPhones de prueba.",
                "Pregúntale si tiene su cuenta de Apple en Configuración. Si sí la tiene, revisa el permiso «Sign in with Apple» de esa build.")
    known = {
        "timeout": ("tardó demasiado", "La app esperó y nuestro servidor no contestó a tiempo.", "Revisa si el servidor estaba lento o arrancando a esa hora."),
        "server": ("nuestro servidor contestó con error", "La app llegó a nuestro servidor y recibió un error.",
                   "Busca el error 500 de esa misma hora en los registros."),
        "invalid": ("nuestro servidor no aceptó la entrada", f"{method} sí respondió, pero nuestro servidor no aceptó la entrada.",
                    "Si hay otro renglón «servidor» de la misma hora, ahí viene la causa exacta."),
        "expired": ("el intento caducó", f"La persona terminó con {method} después del límite. No es una falla: al volver a tocar el botón entra.",
                    "Nada."),
        "no_token": (f"{method} respondió sin su comprobante", f"{method} dijo que sí, pero no mandó el comprobante (token) que necesitamos.",
                     f"Si se repite, revisa la configuración de {method}."),
        "no_presenter": ("la app no pudo abrir la ventana", f"La app no tenía dónde mostrar la ventana de {method}.", "Es un error de la app: hay que arreglarlo."),
        "no_account": ("no se pudo abrir la cuenta", f"{method} sí respondió bien, pero no pudimos usar la cuenta: no dio un correo verificado, o ese "
                       f"correo ya está unido a otra cuenta de {method}.", "Pregúntale con qué correo entra normalmente."),
        "NoCredentialException": ("el teléfono no tiene cuenta de Google", "Android no encontró ninguna cuenta de Google en el teléfono.",
                                  "Que agregue su cuenta de Google en Ajustes, o que entre con correo."),
    }
    if reason in known:
        return known[reason]
    if f["etapa"] == "servidor":
        detail = OUR_MESSAGES.get(str(error)) if error is not None else None
        cause = type(error.__context__).__name__ if error is not None and error.__context__ is not None else ""
        said = detail or (f"el error fue {cause or reason}")
        return (f"no pudimos comprobar la respuesta de {method}", f"{method} respondió, pero nuestro servidor no pudo comprobarlo: {said}.",
                "Abajo viene el lugar del código donde falló.")
    number = f" (código {code})" if code is not None else ""
    return (f"{method} falló en {place}: {reason}{number}", f"El {'teléfono' if f['plataforma'] != 'web' else 'navegador'} recibió el error {reason}{number} de "
            f"{method}. Todavía no tenemos escrita su explicación.", "Pásale este correo a Claude para que lo investigue.")


def story(fields: dict, sender: str, error: BaseException | None = None) -> dict:
    title, what, following = _meaning(fields, error)
    phone = PLACES[fields["plataforma"]]
    if fields.get("os"):
        phone += f" (sistema {fields['os']})"
    if fields.get("app"):
        phone += f", app {fields['app']}"
    inner = ""
    if fields.get("inner_domain"):
        inner = f"{fields['inner_domain']} {fields.get('inner_code', '')}".strip()
    return {"title": title, "what": what, "next": following, "phone": phone, "trail": trail(sender) or "sin pasos anteriores",
            "where": where(error) or inner or "falló en el teléfono, no en nuestro servidor"}
