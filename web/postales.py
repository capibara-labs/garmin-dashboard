"""The postcards of the ordered trips, server side (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 6 and section 5): the postcard of a stamp or of a town the
person passed (`GET /api/postales/...`), the ones won this week for Hoy (`ui.postales`) and the towns of the passport. The content is
`viaje/postales/<trip>.yaml`: a place without content has no postcard. Everything is the person's own: anything else answers the same 404."""
from datetime import date, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

import viaje as datos_viaje
from dashboard import i18n, unidades
from viaje import orden
from viaje import postales as content

from . import grupos, lecturas, perfil, premios, sello_marca, vestuario, viaje_km, viajes_en_orden
from .deps import actual, get_db
from .modelos import Grupo, MiembroGrupo, PasoLugar, Sello, Viaje, ViajeTramo, Visto

router = APIRouter()
DAYS_ON_HOY = 7   # a new postcard stays on Hoy this many days after the day it was won
MAX_ON_HOY = 5
MAX_PEOPLE = sello_marca.MAX_CARAS   # runners drawn and names signed; the rest is a number
OPENED = "abierta"   # the value of `p:<id>` once the card was opened
_NO_CACHE = {"Cache-Control": "no-store"}


def con_postal(pais: str, ruta: str) -> bool:
    """True when the stamp of that stage has a postcard."""
    return content.tiene(pais, ruta)


def _place(pais: str, lugar: str, idioma: str) -> tuple[str, str]:
    """(name, drawing id) of a place of an ordered trip."""
    trip = orden.load(pais)
    town = next(t for s in trip["stages"] for t in s["towns"] if t["id"] == lugar)
    return (town["name_en"] if idioma == "en" else town["name"]), town["drawing"]


def first_name(user) -> str:
    words = (user.nombre or grupos.nombre_de(user).split("@")[0]).split()   # never a whole e-mail address on a postcard
    return words[0] if words else ""


def people(db, usuario, clave: str, pais: str, outfit: list, km_of: dict | None = None) -> tuple[list, int, list, int]:
    """(runners to draw, how many more, names that sign, how many more). The person comes first, wearing `outfit` (the one of that day); in a group they
    still belong to, the members who share and are not blocked follow with what they wear now (with `km_of` = {user id: km}, those with more km first).
    Outside the group: only the person."""
    from .moderation.hidden import hidden_for
    from .viaje_grupo import colores_de, tramos_de_grupos
    members = grupos.miembros_de(db, int(clave[1:])) if clave != "p" else []
    everybody = [u for _, u in members]
    active = sorted((m.id, u) for m, u in members if not m.pausado) if any(u.id == usuario.id for u in everybody) else []
    hidden = hidden_for(db, usuario.id).people if active else set()
    others = [u for _, u in active if u.id != usuario.id and u.id not in hidden]
    if km_of is not None:
        others.sort(key=lambda u: -km_of.get(u.id, 0.0))   # stable: ties keep the join order
    drawn = [usuario, *others][:MAX_PEOPLE]
    ids = [u.id for u in drawn]
    colors = (colores_de(tramos_de_grupos(db, [int(clave[1:])]).get(int(clave[1:]), []), [*(u.id for _, u in active), usuario.id])
              if active else {usuario.id: 1})
    wears = vestuario.de_varias(db, ids[1:], pais) if ids[1:] else {}
    photos = perfil.urls_foto(db, ids)
    runners = [{"yo": u.id == usuario.id, "color": colors.get(u.id, 1), "viste": outfit if u.id == usuario.id else wears.get(u.id, []),
                **({"foto": photos[u.id]} if u.id in photos else {})} for u in drawn]
    names = [n for n in (first_name(u) for u in [usuario, *others]) if n]
    more = 1 + len(others) - len(drawn)
    return runners, more, names[:MAX_PEOPLE], max(0, len(names) - MAX_PEOPLE)


def _group_km(db, usuario, clave: str, ruta: str) -> float | None:
    """The km the group really did on that route (what its stamp says), as the passport works it out."""
    out = None
    for gid, ruta_id, km, _, _ in lecturas.tramos_de_persona(db, usuario.id):
        if gid is not None and km is not None and f"g{gid}" == clave and ruta_id == ruta:
            out = km
    return out


def _message(request: Request, *, town: bool, group: bool, walking: bool, name: str, note: str, km: str | None) -> str:
    from .viaje import _t
    if town:
        return _t(request, "viaje.postal_pueblo_grupo" if group else "viaje.postal_pueblo", lugar=name, nota=note)
    if group:
        return _t(request, "viaje.postal_grupo" if km else "viaje.postal_grupo_sin_km", lugar=name, km=km)
    if not km:
        return _t(request, "viaje.postal_solo_sin_km", lugar=name, nota=note)
    return _t(request, "viaje.postal_solo_caminando" if walking else "viaje.postal_solo", lugar=name, nota=note, km=km)


def postcard(db, request: Request, usuario, pais: str, ruta: str, clave: str, lugar: str | None) -> dict | None:
    """The postcard of a stamp of the person (`lugar` None) or of a town they passed, or None."""
    from . import viaje as web_viaje   # lazy: web.viaje imports this module
    if pais not in orden.TRIPS or (clave == "p" and not viajes_en_orden.persona_lo_tiene(usuario)):
        return None
    town = lugar is not None
    if town:
        if content.de_pueblo(pais, lugar) is None:
            return None
        row = db.scalar(sa.select(PasoLugar).where(PasoLugar.usuario_id == usuario.id, PasoLugar.pais == pais, PasoLugar.ruta == ruta,
                                                    PasoLugar.clave == clave, PasoLugar.lugar == lugar))
    else:
        lugar = content.lugar_de(pais, ruta)
        row = db.scalar(sa.select(Sello).where(Sello.usuario_id == usuario.id, Sello.pais == pais, Sello.ruta == ruta, Sello.clave == clave))
    entry = content.de(pais, lugar) if row is not None and lugar is not None else None
    if entry is None:
        return None
    idioma = request.state.idioma
    group = clave != "p"
    member = group and db.scalar(sa.select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == int(clave[1:]), MiembroGrupo.usuario_id == usuario.id)) is not None
    live = db.get(Grupo, int(clave[1:])) if group else None
    group_name = None if not group else live.nombre if live is not None else getattr(row, "grupo_nombre", None)
    name, drawing = _place(pais, lugar, idioma)
    collection = vestuario.colecciones_de(db, usuario.id, [pais])
    outfit = vestuario.puesto_el_dia(collection[pais], row.fecha)
    stamp = km = None
    if not town:
        zone = datos_viaje.cargar(pais, idioma)
        route = (datos_viaje.ruta_de(pais, ruta, grupo=True, idioma=idioma) if group else None) or datos_viaje.ruta_de(pais, ruta, idioma=idioma)
        stamp = web_viaje._sello(request, zone, route, ruta, row, row.fecha, grupo=group, viste={}, colecciones=collection,
                                 km_hecho=_group_km(db, usuario, clave, ruta) if group else None, nombre_grupo=group_name)
        km = stamp["km"] or None
        if member:
            from .moderation.hidden import hidden_for
            stamp.update(sello_marca.caras_de_grupo(db, usuario.id, int(clave[1:]), hidden_for(db, usuario.id).people))
    runners, more, names, more_names = people(db, usuario, clave, pais, outfit)
    note = entry["nota"][idioma if idioma == "en" else "es"]
    code = "en" if idioma == "en" else "es"
    return {"tipo": content.TOWN if town else "lugar", "lugar": name, "dibujo": drawing, "fecha": web_viaje._fecha(request, row.fecha), "km": km,
            "unidad": unidades.normalize(usuario.unidades), "modo": sello_marca.modo_de(ruta), "grupo": group_name,
            "escena": None if town else stamp["escenas"].get("llegada"),
            "mensaje": _message(request, town=town, group=group, walking=datos_viaje.es_caminata(ruta), name=name, note=note,
                                km=None if km is None else web_viaje._num(km)),
            "firma": names, "firma_mas": more_names, "corredores": runners, "resto": more,
            "fotos": [{"src": f"/postales/{p['archivo']}", "titulo": p["titulo"][code], "texto": p["texto"][code], "alt": p["alt"][code],
                       "autor": p["autor"], "licencia": p["licencia"], "liga": p["liga"], "recortada": p["recortada"]} for p in entry["fotos"]],
            "historia": entry["historia"][code], "sello": stamp,
            "resumen": not town and row.relleno is None and (not group or bool(member))}


@router.get("/api/postales/{pais}/{ruta}/{clave}")
def ver(request: Request, pais: str, ruta: str, clave: str, lugar: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    """One of the person's own postcards; anything else (not theirs, no content) is the same 404."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_NO_CACHE)
    valid = clave == "p" or (clave[:1] == "g" and clave[1:].isdecimal() and len(clave) < 12)
    out = postcard(db, request, usuario, pais, ruta, clave, lugar) if valid else None
    if out is None:
        return JSONResponse({"error": "no_postcard"}, status_code=404, headers=_NO_CACHE)
    return JSONResponse(out, headers=_NO_CACHE)


# ---- Hoy and the phone notice ----
def announceable(db, usuario, rows) -> list[tuple]:
    """Of `rows` = (kind 1 stamp | 0 town, trip, route, key, town or "", day won, row id), the ones that are a postcard the person is told about:
    with content, of a trip they can open, and not of a group trip where they put in 0 km. Each one is (order key, id, trip, route, key, place,
    day, is a stamp); the order key follows the day and then the way travelled."""
    own = viajes_en_orden.persona_lo_tiene(usuario)
    found = []
    for kind, pais, ruta, clave, lugar, day, row_id in rows:
        stamp = kind == 1
        place = content.lugar_de(pais, ruta) if stamp else lugar
        if (clave == "p" and not own) or place is None or not (con_postal(pais, ruta) if stamp else content.de_pueblo(pais, place)):
            continue
        position = orden.stage_ids(pais).index(ruta.removesuffix(datos_viaje.SUFIJO_CAMINATA))
        ident = f"{pais}/{ruta}/{clave}" + ("" if stamp else f"/{place}")
        found.append(((day, position, kind, row_id), ident, pais, ruta, clave, place, day, stamp))
    if any(f[4] != "p" for f in found):
        mute = premios.viajes_sin_km(db, usuario.id)
        found = [f for f in found if f[4] == "p" or (int(f[4][1:]), f[3].removesuffix(datos_viaje.SUFIJO_CAMINATA)) not in mute]
    return found


def place_name(pais: str, lugar: str, idioma: str) -> str:
    return _place(pais, lugar, idioma)[0]


# ---- Hoy ----
def _goal_waiting(db, usuario, pais: str, ruta: str, clave: str, hoy: date) -> bool:
    """True while the arrival at that goal is what the trip is showing (`llego_meta`): the system opened the next stage right after it, a few days ago at
    most and with no km since."""
    from .viaje_etapas import banner_vigente, base_de
    owner = Viaje.usuario_id == usuario.id if clave == "p" else Viaje.grupo_id == int(clave[1:])
    trip = db.scalar(sa.select(Viaje).where(owner, Viaje.pais == pais))
    if trip is None or trip.ruta is None:
        return False
    tramos = db.scalars(sa.select(ViajeTramo).where(ViajeTramo.viaje_id == trip.id).order_by(ViajeTramo.id)).all()
    live = [t for t in tramos if not t.cerrado and t.ruta == trip.ruta]
    before = [t for t in tramos if t.cerrado and t.ruta != trip.ruta and orden.zone_of(t.ruta) == pais]
    if not any(t.auto_inicio for t in live) or not before or base_de(before[-1].ruta) != base_de(ruta):
        return False
    acts = viaje_km.de_personas(db, [t.usuario_id for t in live if t.usuario_id is not None], min(t.desde for t in live))
    return banner_vigente(min((t.abierto for t in live if t.abierto is not None), default=None), hoy, [a for rows in acts.values() for a in rows])


def _until(day: date, idioma: str) -> str:
    """«3 de enero» / «January 3»."""
    return i18n.t("viaje.postal_dia", idioma, d=day.day, m=i18n.t("motor.meses_largos", idioma).split(",")[day.month - 1])


def de_hoy(db, usuario, hoy: date, idioma: str = "es") -> list[dict]:
    """`ui.postales`: the postcards (stamps and towns) won in the last `DAYS_ON_HOY` days and not dismissed, the newest first, at most `MAX_ON_HOY`.
    Stamps and towns of before, or delivered by a backfill, have no `postal_desde` and never enter; a group trip where the person put in 0 km neither."""
    since = hoy - timedelta(days=DAYS_ON_HOY)
    queries = [sa.select(sa.literal(kind).label("kind"), model.pais, model.ruta, model.clave, place.label("lugar"), model.postal_desde.label("day"), model.id)
               .where(model.usuario_id == usuario.id, model.postal_desde >= since, model.postal_desde <= hoy)
               for kind, model, place in ((1, Sello, sa.literal("")), (0, PasoLugar, PasoLugar.lugar))]
    found = announceable(db, usuario, db.execute(sa.union_all(*queries)).all())
    if not found:
        return []
    seen = {k: (closed, value) for k, closed, value in db.execute(sa.select(Visto.clave, Visto.cerrada, Visto.valor).where(
        Visto.usuario_id == usuario.id, Visto.clave.in_([f"p:{f[1]}" for f in found])))}
    found = sorted((f for f in found if seen.get(f"p:{f[1]}", (None, None))[0] is None),
                   key=lambda f: (f[6], f[7], f[0]), reverse=True)[:MAX_ON_HOY]
    gids = {int(f[4][1:]) for f in found if f[4] != "p"}
    names = dict(db.execute(sa.select(Grupo.id, Grupo.nombre).where(Grupo.id.in_(gids))).all()) if gids else {}
    out = []
    for _, ident, pais, ruta, clave, place, day, stamp in found:
        name, drawing = _place(pais, place, idioma)
        card = {"id": ident, "lugar": name, "dibujo": drawing, "titulo": i18n.t("viaje.postal_ganaste", idioma, lugar=name),
                "de": i18n.t("viaje.postal_de_tuyo", idioma) if clave == "p" else names.get(int(clave[1:])) or i18n.t("viaje.postal_de_grupo", idioma),
                "hasta": _until(day + timedelta(days=DAYS_ON_HOY), idioma), "abierta": seen.get(f"p:{ident}", (None, None))[1] == OPENED}
        base = ruta.removesuffix(datos_viaje.SUFIJO_CAMINATA)
        goal = stamp and next(s["goal"] for s in orden.load(pais)["stages"] if s["id"] == base)
        if goal and _goal_waiting(db, usuario, pais, ruta, clave, hoy):
            card["sigue"] = "#viaje/mio" if clave == "p" else f"#juntos/{clave[1:]}/viaje"
        out.append(card)
    return out


# ---- The passport ----
def pueblos_del_pasaporte(db, usuario, zonas, solo_ganados) -> dict[str, dict]:
    """{trip: {total, ganadas: [{id, lugar, dibujo, fecha (a date)}]}} of the towns with a postcard, for the trips in `zonas`. A town passed in two
    trips of the person shows once (the first). Of a trip in `solo_ganados` (switch off) only what was won with a group. No content, no query."""
    towns = {z: [t for t in content.pueblos(z) if content.de_pueblo(z, t["id"]) is not None] for z in zonas if z in orden.TRIPS}
    towns = {z: ts for z, ts in towns.items() if ts}
    if not towns:
        return {}
    rows = db.execute(sa.select(PasoLugar.pais, PasoLugar.ruta, PasoLugar.clave, PasoLugar.lugar, PasoLugar.fecha)
                      .where(PasoLugar.usuario_id == usuario.id, PasoLugar.pais.in_(list(towns)))
                      .order_by(PasoLugar.fecha, PasoLugar.id)).all()
    first: dict[tuple, tuple] = {}
    for pais, ruta, clave, lugar, fecha in rows:
        if pais in solo_ganados and clave == "p":
            continue
        first.setdefault((pais, lugar), (ruta, clave, fecha))
    return {z: {"total": len(ts), "ganadas": [{"id": f"{z}/{ruta}/{clave}/{t['id']}", "town": t, "fecha": fecha}
                                              for t in ts if (z, t["id"]) in first for ruta, clave, fecha in [first[(z, t["id"])]]]}
            for z, ts in towns.items()}
