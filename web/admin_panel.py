"""/admin/panel: activity and people, for the admin only (anyone else gets a 404). Read-only and server-rendered.

The only admin dashboard: usage (web/uso.py), people and system health in one page; `?dias=` (7, 30 or 90) moves whatever depends on a period.
It shows names and e-mails (the owner asked for them), so nothing here may reach data.json or any other person.
Every figure comes from aggregate queries: the number of queries does not grow with the number of accounts.
"""
from datetime import date, datetime, timedelta, timezone

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from . import admin_panel_health, auth, hora, uso
from .admin import admin_de
from .atleta import crudo_de
from .deps import actual, get_db, render, settings as get_settings
from .modelos import (ActividadManual, ConexionFuente, DatoGarmin, Dispositivo, Noche, Plan, SourceDiagnostic, Subida, UsoDiario,
                      Usuario)
from .sources import connection_reports, store
from .sources.standard import SOURCES
from .tube_farewell import ALIVE_WINDOW

router = APIRouter()
STOPPED_DAYS = 7   # had phone data and sent nothing for this long
CARD_ACTIVITIES = 10
TOP_ROWS = 10   # people shown before «see all»
PERSON_DAYS = 30
SOURCE_NAMES = {"strava": "Strava", "adidas": "Adidas Running", "apple": "Apple Watch", "garmin": "Garmin", "samsung": "Samsung",
                "pixel": "Pixel Watch", "fitbit": "Fitbit", "huawei": "Huawei", "xiaomi": "Xiaomi", "amazfit": "Amazfit",
                "polar": "Polar", "coros": "COROS", "suunto": "Suunto"}


def _accounts(db: Session, only: int | None = None) -> dict[int, Usuario]:
    """Live accounts, without deleted, merged or `.test` ones (everybody the dashboard counts)."""
    query = sa.select(Usuario).where(Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None))
    if only is not None:
        query = query.where(Usuario.id == only)
    return {u.id: u for u in db.scalars(query) if not auth.es_correo_prueba(u.correo)}


def _grouped(db: Session, owner, value, *where, only: int | None = None) -> dict:
    """{user id: value} with one GROUP BY query."""
    if only is not None:
        where = (*where, owner == only)
    return dict(db.execute(sa.select(owner, value).where(*where).group_by(owner)).all())


def _day(value) -> str | None:
    return str(value)[:10] if value else None


def people(db: Session, now: datetime, accounts: dict[int, Usuario], only: int | None = None) -> list[dict]:
    """One row per account. `now` is naive UTC."""
    seen = _grouped(db, UsoDiario.usuario_id, sa.func.max(UsoDiario.dia), UsoDiario.evento == "abrir", only=only)

    # activity rows by origin: last workout and, for phone origins, which platform
    workouts: dict[int, list] = {}
    query = sa.select(ActividadManual.usuario_id, ActividadManual.origen, sa.func.max(ActividadManual.fecha),
                      sa.func.max(ActividadManual.creada)).where(ActividadManual.oculta.is_(False))
    if only is not None:
        query = query.where(ActividadManual.usuario_id == only)
    for uid, origin, day, created in db.execute(query.group_by(ActividadManual.usuario_id, ActividadManual.origen)):
        workouts.setdefault(uid, []).append((origin, day, created))

    nights: dict[int, list] = {}
    query = sa.select(Noche.usuario_id, Noche.fuente, sa.func.max(sa.case((Noche.dormido_s > 0, Noche.fecha))),
                      sa.func.max(Noche.actualizado), sa.func.count())
    if only is not None:
        query = query.where(Noche.usuario_id == only)
    for uid, source, day, updated, count in db.execute(query.group_by(Noche.usuario_id, Noche.fuente)):
        nights.setdefault(uid, []).append((source, day, updated, count))

    garmin_workout = _grouped(db, DatoGarmin.usuario_id, sa.func.max(DatoGarmin.contenido["startTimeLocal"].as_string()),
                              DatoGarmin.tipo == "actividad", only=only)
    garmin_night = _grouped(db, DatoGarmin.usuario_id, sa.func.max(DatoGarmin.clave), DatoGarmin.tipo == "sueno",
                            DatoGarmin.contenido["sleepTimeSeconds"].as_integer() > 0, only=only)
    tube_upload = _grouped(db, Subida.usuario_id, sa.func.max(Subida.fecha), Subida.ok.is_(True), only=only)
    connection = _grouped(db, ConexionFuente.usuario_id, sa.func.max(ConexionFuente.last_used_at), only=only)
    with_plan = set(_grouped(db, Plan.usuario_id, sa.func.count(), only=only))
    devices = _grouped(db, Dispositivo.usuario_id, sa.func.max(Dispositivo.plataforma), only=only)

    latest = sa.select(sa.func.max(SourceDiagnostic.id)).group_by(SourceDiagnostic.usuario_id)
    if only is not None:
        latest = latest.where(SourceDiagnostic.usuario_id == only)
    diagnostics = {d.usuario_id: d for d in db.scalars(sa.select(SourceDiagnostic).where(SourceDiagnostic.id.in_(latest)))}

    rows = []
    for uid, u in accounts.items():
        acts, slept, diagnostic = workouts.get(uid, []), nights.get(uid, []), diagnostics.get(uid)
        sources = {origin for origin, _, _ in acts if origin in SOURCES} | {s for s, _, _, _ in slept if s in SOURCES}
        if diagnostic is not None:
            sources.add(diagnostic.fuente)
        stamps = [c for origin, _, c in acts if origin in SOURCES] + [u_ for _, _, u_, _ in slept]
        stamps += [connection.get(uid), diagnostic.creado if diagnostic else None]
        phone_last = max((s for s in stamps if s), default=None)
        last_tube = tube_upload.get(uid)
        tube = bool(last_tube and last_tube >= now - ALIVE_WINDOW)
        manual_only = not sources and not last_tube and any(origin not in SOURCES for origin, _, _ in acts)
        days = [_day(d) for _, d, _ in acts] + [_day(garmin_workout.get(uid))]
        sleep_days = [_day(d) for _, d, _, _ in slept] + [_day(garmin_night.get(uid))]
        platform = "apple" if "apple" in sources else "hc" if "hc" in sources else None
        version = str(diagnostic.datos.get("app") or "") if diagnostic else ""
        rows.append({
            "id": uid, "name": " ".join(filter(None, (u.nombre, u.apellido))) or u.apodo or "", "email": u.correo,
            "handle": u.usuario or "", "signup": u.creado.date().isoformat(), "seen": _day(seen.get(uid)),
            "apple": "apple" in sources, "hc": "hc" in sources, "tube": tube, "manual_only": manual_only,
            "last_sync": _day(max((s for s in (phone_last, last_tube) if s), default=None)),
            "stopped": bool(sources and phone_last and phone_last < now - timedelta(days=STOPPED_DAYS)),
            "last_workout": max((d for d in days if d), default=None), "last_night": max((d for d in sleep_days if d), default=None),
            "nights": sum(n for _, _, _, n in slept), "platform": platform, "device": devices.get(uid), "version": version,
            "plan": uid in with_plan, "error": str(diagnostic.datos.get("error") or "") if diagnostic else ""})
    rows.sort(key=lambda r: (r["seen"] or "", r["signup"], r["id"]), reverse=True)
    return rows


def overview(db: Session, today: date, now: datetime, days: int = PERSON_DAYS) -> dict:
    accounts = _accounts(db)
    ids = set(accounts)
    rows = people(db, now, accounts)
    opens = uso.aperturas(db, today, ids)
    usage = uso.resumen(db, today, days, accounts, opens)
    for row in rows:
        row["usage"] = usage["personas"][row["id"]]
    actives: dict[date, set[int]] = {}
    for uid, by_day in opens.items():
        for day in by_day:
            actives.setdefault(day, set()).add(uid)
    monday = (today - timedelta(days=today.weekday())).isoformat()
    return {
        "days": days, "usage": usage, "figures": {**usage["cifras"], "new_week": sum(r["signup"] >= monday for r in rows)},
        "retention": admin_panel_health.retention(rows, actives, today),
        "features": admin_panel_health.feature_use(db, today, ids, days),
        "health": admin_panel_health.health(db, rows, today, now, days),
        "sources": {k: sum(r[k] for r in rows) for k in ("apple", "hc", "tube", "manual_only")},
        "stopped": [r for r in rows if r["stopped"]], "people": rows,
    }


def recent_activities(db: Session, user_id: int) -> list[dict]:
    """The last activities as origin, date and type: no names, notes, distances or routes."""
    out = [{"origin": o, "day": d.isoformat(), "kind": k} for o, d, k in db.execute(
        sa.select(ActividadManual.origen, ActividadManual.fecha, ActividadManual.tipo)
        .where(ActividadManual.usuario_id == user_id, ActividadManual.oculta.is_(False))
        .order_by(ActividadManual.fecha.desc(), ActividadManual.id.desc()).limit(CARD_ACTIVITIES))]
    started = DatoGarmin.contenido["startTimeLocal"].as_string()
    for start, kind in db.execute(sa.select(started, DatoGarmin.contenido[("activityType", "typeKey")].as_string())
                                  .where(DatoGarmin.usuario_id == user_id, DatoGarmin.tipo == "actividad")
                                  .order_by(started.desc()).limit(CARD_ACTIVITIES)):
        out.append({"origin": "garmin", "day": _day(start) or "", "kind": kind or ""})
    out.sort(key=lambda a: a["day"], reverse=True)
    return out[:CARD_ACTIVITIES]


def last_connection(db: Session, user_id: int) -> dict | None:
    """Where this person's «connect» stands, as last reported by their phone."""
    found = connection_reports.of_person(db, user_id)
    if not found:
        return None
    r = found[-1]
    source = SOURCE_NAMES.get(r.elegida, r.elegida)
    return {"case": r.caso, "day": r.ultima.date().isoformat(), "times": r.veces,
            "who": " · ".join(filter(None, (source, {"android": "Android", "ios": "iPhone"}[r.plataforma])))}


def _clock(request: Request, db: Session, admin: Usuario) -> tuple[date, datetime]:
    """The admin's local day and the naive UTC instant the tables use."""
    now = request.app.state.reloj()
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)
    return hora.hoy_de(request.app.state.reloj, crudo_de(db, admin)), now


@router.get("/admin/uso")
def old_usage_page(request: Request, usuario=Depends(actual), settings=Depends(get_settings)):
    """The usage page joined the dashboard: old links and bookmarks still work."""
    admin_de(usuario, settings)
    return RedirectResponse(f"/admin/panel?dias={uso.dias_de(request.query_params.get('dias'))}", 303)


@router.get("/admin/panel")
def panel_page(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    today, now = _clock(request, db, admin)
    days = uso.dias_de(request.query_params.get("dias"))
    return render(request, "admin_panel.html", atleta=admin, pref="", r=overview(db, today, now, days), periods=uso.DIAS_VISTA, top_rows=TOP_ROWS)


@router.get("/admin/panel/{ident}")
def person_page(ident: int, request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    today, now = _clock(request, db, admin)
    accounts = _accounts(db, ident)
    if not accounts:
        raise HTTPException(404)
    ids = {ident}
    usage = uso.por_persona(db, today, PERSON_DAYS, ids, uso.aperturas(db, today, ids),
                            uso.eventos(db, today - timedelta(days=PERSON_DAYS - 1), ids))[ident]
    return render(request, "admin_person.html", atleta=admin, pref="", p=people(db, now, accounts, only=ident)[0], usage=usage, days=PERSON_DAYS,
                  diagnostics=store.diagnostic_lines(db, ident), activities=recent_activities(db, ident),
                  connection=last_connection(db, ident))
