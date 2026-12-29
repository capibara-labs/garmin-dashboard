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
INSTANT_SECONDS = 2   # nobody can read, type or close anything in less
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


def seconds_to_fail(sender: str) -> float | None:
    """Seconds between the tap and the failure just noted; None when they are not one right after the other."""
    with _lock:
        steps = _steps.get(sender, ())[-2:]
    return steps[1][0] - steps[0][0] if [s[1] for s in steps] == ["asked", "failed"] else None


def _meaning(f: dict, error: BaseException | None, seconds: float | None = None) -> tuple[str, str, str]:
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
    instant = seconds is not None and seconds < INSTANT_SECONDS
    test_device = ("Si acabamos de subir o de mandar a revisión una build, lo más probable es que sea la revisión automática de Apple y no una persona: "
                   "no hagas nada. Si no, ")
    if f["metodo"] == "apple" and reason == "unknown":
        sure = ("falló en menos de 2 segundos, sin que nadie alcanzara a escribir o cerrar nada" if instant
                else "el iPhone no pudo completar la entrada con Apple")
        return ("el iPhone no pudo abrir Entrar con Apple (error 1000)",
                f"Seguro: {sure}, y nuestro servidor no rechazó nada. Apple solo contesta «error desconocido» (1000), sin la causa. Probable: ese iPhone "
                "no tiene una cuenta de Apple con sesión iniciada, o le falta la verificación en dos pasos.",
                test_device + "pregúntale si tiene su cuenta de Apple en Configuración; mientras, puede entrar con su correo y un código.")
    if f["metodo"] == "google" and f["plataforma"] == "ios" and reason == "google_error" and code == 1:   # kGIDSignInErrorCodeUnknown = -1
        if instant:   # AppAuth's «Unable to open Safari»: the only way to fail before the sheet shows
            return ("el iPhone no abrió la ventana de Google (código 1)",
                    "Seguro: falló en menos de 2 segundos, sin que nadie alcanzara a escribir o cerrar nada, y nuestro servidor no rechazó nada. Probable: "
                    "el iPhone no dejó abrir la ventana de Google. Pasa, por ejemplo, cuando está bloqueado en una sola app (Acceso guiado), como los de prueba.",
                    test_device + "pregúntale si tiene activado Acceso guiado; mientras, puede entrar con su correo y un código.")
        return ("Google falló sin decir por qué (código 1)",
                "Seguro: la entrada con Google terminó con error y no fue porque la persona cerrara la ventana. Google solo contesta «error desconocido» "
                "(código 1), sin la causa. Probable: Google contestó algo que su librería no esperaba.",
                "Si le pasa a varias personas, pásale este correo a Claude. Mientras, la persona puede entrar con su correo y un código.")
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
    title, what, following = _meaning(fields, error, seconds_to_fail(sender))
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
