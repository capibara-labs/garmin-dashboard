"""Letting go of the tube (docs/historial/PLAN_SUENO.md decision 6): when the phone already delivers data, the web disconnects the person's
GitHub copy by itself, asks GitHub to stop its workflow and reminds them to delete it for as long as it keeps running."""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from dashboard import i18n

from .deps import actual, formulario, get_db, render
from .modelos import ConexionFuente, Usuario
from .permisos import puede_editar

log = logging.getLogger("web.tube_farewell")

# Their copy runs three times a day: two days of silence means it was deleted or disabled.
ALIVE_WINDOW = timedelta(hours=48)
SNOOZE = timedelta(days=3)
DESCRIPTION = "Garmin desconectado: tus datos ya llegan por el celular"
GUIDE_URL = "/copia-github"


def _naive(moment: datetime) -> datetime:
    """The tables keep naive UTC."""
    if moment.tzinfo is None:
        return moment
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def _now(request: Request) -> datetime:
    return _naive(request.app.state.reloj())


def _disable_workflow(app, installation_id: int | None, repo: str | None) -> None:
    """Best effort, short timeout: never fails the upload."""
    from . import conexion
    settings = app.state.settings
    if not (installation_id and repo and (settings.app_github or getattr(app.state, "github_app", None))):
        return
    try:
        conexion.app_de(app, settings).deshabilitar(installation_id, repo)
    except Exception as error:   # noqa: BLE001
        log.warning("could not disable the workflow: %s", getattr(error, "status", type(error).__name__))


def _is_engine(repo: str | None) -> bool:
    """The repo that holds all the code (the owner's tube lived there): it must never be offered as a copy to delete."""
    from . import tubo
    return bool(repo) and repo.lower() == tubo.WORKFLOW.split("/.github/")[0].lower()


def release(request: Request, db: Session, user: Usuario) -> None:
    """A good upload from the phone arrived: drop the tube connection (stored data stays). Idempotent; never raises."""
    from . import ajustes_web
    try:
        if not (user.repo_id or user.gh_instalacion):
            return
        user_id, repo, repo_id, installation_id = user.id, user.repo, user.repo_id, user.gh_instalacion
        db.commit()   # no open transaction while talking to GitHub
        _disable_workflow(request.app, installation_id, repo)
        user = db.get(Usuario, user_id)
        ajustes_web.desconectar_garmin(db, user, DESCRIPTION)
        user.tube_watch_seen_at = None
        if repo_id and not _is_engine(repo):
            user.former_repo, user.former_repo_id, user.tube_released_at = repo, repo_id, _now(request)
            user.tube_retry_at = user.tube_reminder_hidden_until = None
        db.commit()
    except Exception:   # noqa: BLE001
        db.rollback()
        log.warning("could not release the tube", exc_info=True)


def stamp_attempt(db: Session, repo_id: int, now: datetime) -> None:
    """An unlinked repository knocked: if it is a copy we let go, remember it is still running. `repo_id` comes from the verified token."""
    people = list(db.scalars(select(Usuario).where(Usuario.former_repo_id == repo_id, Usuario.borrado.is_(None),
                                                   Usuario.fusionada_en.is_(None))))
    for person in people:
        person.tube_retry_at = _naive(now)
    if people:
        db.commit()


def watch_seen(db: Session, user: Usuario, now: datetime) -> None:
    """The phone app reads the watch's workouts: from now on the person is asked to disconnect the old way. Does not commit."""
    if (user.repo_id or user.gh_instalacion) and user.tube_watch_seen_at is None:
        user.tube_watch_seen_at, user.tube_reminder_hidden_until = _naive(now), None


def dialog(db: Session, user: Usuario, now: datetime, language: str) -> dict | None:
    """`ui.tube_dialog` of the person's own data.json, the three steps of leaving the old way: `conectar` (a card: connect the watch in
    the app), `desconectar` (the app already sees the watch: ask) and `borrar` (disconnected: delete the copy). The JS only paints."""
    if user.repo_id or user.gh_instalacion:
        connected = db.scalar(select(ConexionFuente.id).where(ConexionFuente.usuario_id == user.id, ConexionFuente.revoked_at.is_(None)).limit(1))
        step = "desconectar" if user.tube_watch_seen_at and connected else None if connected else "conectar"
    else:
        step = "borrar" if state(db, user, now) is not None else None
    hidden = user.tube_reminder_hidden_until and _naive(now) < user.tube_reminder_hidden_until
    if step is None or (hidden and step != "conectar"):
        return None
    return {"paso": step, **{k: i18n.t(f"copia.{step}.{k}", language) for k in ("titulo", "texto", "si", "no")}}


CLEARED = {"tube_watch_seen_at": None, "former_repo": None, "former_repo_id": None, "tube_released_at": None, "tube_retry_at": None, "tube_reminder_hidden_until": None}


def forget(db: Session, user_id: int, repo_id: int | None = None) -> None:
    """The person (or the repository) is connected again, or the copy stopped. Does not commit."""
    who = Usuario.id == user_id
    if repo_id is not None:
        who = or_(who, Usuario.former_repo_id == repo_id)
    db.execute(update(Usuario).where(who).values(**CLEARED))


def state(db: Session, user: Usuario, now: datetime) -> Usuario | None:
    """The person if a farewell is pending, else None. Clears it for good once their copy has been silent long enough."""
    if user.tube_released_at is None:
        return None
    last_sign = max(user.tube_released_at, user.tube_retry_at or user.tube_released_at)
    if _naive(now) - last_sign >= ALIVE_WINDOW or _is_engine(user.former_repo):
        forget(db, user.id)
        db.commit()
        return None
    return user


def reminder(db: Session, user: Usuario, now: datetime, language: str) -> dict | None:
    """`ui.tube_farewell` of the person's own data.json: texts decided here, the JS only paints."""
    if state(db, user, now) is None or (user.tube_reminder_hidden_until and _naive(now) < user.tube_reminder_hidden_until):
        return None
    key = "copia.aviso_sigue" if user.tube_retry_at else "copia.aviso_nuevo"
    return {"texto": i18n.t(key, language), "guia": {"texto": i18n.t("copia.como", language), "url": GUIDE_URL},
            "borrada": i18n.t("copia.listo", language), "luego": i18n.t("copia.luego", language)}


def count_still_running(db: Session, now: datetime) -> int:
    """People already disconnected whose copy was seen lately (deleted, merged and test accounts do not count)."""
    since = _naive(now) - ALIVE_WINDOW
    emails = db.scalars(select(Usuario.correo).where(Usuario.tube_retry_at >= since, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None)))
    return sum(1 for email in emails if not email.lower().partition("@")[2].endswith(".test"))


router = APIRouter()


@router.get(GUIDE_URL)
def guide(request: Request, usuario=Depends(actual), db=Depends(get_db)):
    if usuario is None:
        return RedirectResponse("/entrar", 303)
    pending = state(db, usuario, _now(request))
    return render(request, "copia_github.html", atleta=usuario, pref="", repo=pending.former_repo if pending else None)


@router.post("/avisos/copia-github/luego")
def snooze(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Ahora no»: the reminder comes back in three days if the copy is still running. Only one's own."""
    if usuario is None or not puede_editar(db, usuario, usuario.id):
        return JSONResponse({"error": "sesion"}, status_code=403)
    if usuario.tube_released_at is not None or usuario.tube_watch_seen_at is not None:
        usuario.tube_reminder_hidden_until = _now(request) + SNOOZE
        db.commit()
    return {"ok": True}


@router.post("/copia-github/desconectar")
def disconnect(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Sí, desconectar» of the dialog: only when the phone app already sees the watch, so nobody is left without workouts. Only one's own."""
    if usuario is None or not puede_editar(db, usuario, usuario.id):
        return JSONResponse({"error": "sesion"}, status_code=403)
    if usuario.tube_watch_seen_at is not None:
        release(request, db, usuario)
    db.refresh(usuario)
    if usuario.repo_id or usuario.gh_instalacion:
        return JSONResponse({"error": "sigue_conectado"}, status_code=409)
    return {"ok": True}


@router.post("/copia-github/listo")
def deleted(request: Request, form=Depends(formulario), usuario=Depends(actual), db=Depends(get_db)):
    """«Ya la borré»: we cannot look at their GitHub, so their word ends the reminder now instead of after two silent days. Only one's own."""
    if usuario is None or not puede_editar(db, usuario, usuario.id):
        return JSONResponse({"error": "sesion"}, status_code=403)
    if usuario.tube_released_at is not None:
        forget(db, usuario.id)
        db.commit()
    if "application/json" in request.headers.get("accept", ""):   # the notice in Hoy; the guide page posts a plain form
        return {"ok": True}
    return RedirectResponse("/", 303)
