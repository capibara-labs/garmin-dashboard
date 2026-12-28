"""The animated summary of an ordered trip, server side (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 10 and section 5):
`GET /api/viaje/resumen` and `GET /api/grupos/{gid}/viaje/resumen`. It tells the piece of the trip under way (from its start to its goal), or, with
`etapa`, the piece up to a finished stage. Read only: nothing is stamped, delivered or told. No GPS of anybody, no ids, no activity names: the only
coordinates are those of the places of the trip. `armar` is pure; the rest reads with a fixed number of queries whatever the size of the group."""
import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

import viaje as datos_viaje
from viaje import orden

from . import grupos, perfil, postales, vestuario, viaje_estado, viaje_etapas, viaje_etapas_grupo, viaje_grupo, viaje_km, viajes_en_orden
from .deps import actual, get_db
from .modelos import Sello

router = APIRouter()
NOT_STARTED_KM = 0.05   # below this nothing has been walked yet
NAMED_SEALS = 4   # with more stamps than this in the piece, the summary counts the places instead of naming them
_NO_CACHE = {"Cache-Control": "no-store"}


def _start_scene(zone: str, place: str) -> str:
    """The departure scene of a place. Baja California has none of its own: the arrival one of the place, and the generic one for Tijuana."""
    if zone != "baja_california":
        return f"salida-{place}"
    return "salida" if place == orden.load(zone)["start"]["id"] else f"llegada-{place}"


def armar(item: dict, ids: list, lengths: dict, *, state: str, km: float, total: float, shares: list, runners: list, rest: int, group: bool,
          walking: bool, before: float | None = None, postcard: str | None = None) -> dict:
    """The answer of section 5. `item` = the trip as `viaje_etapas.construir` leaves it; `ids` = the stages told, in order; `lengths` = {stage: what it
    measures here} (its towns are scaled to it); `km` of `total` done; `shares` = the parts of the bar; `state` «salida» | «camino» | «llegada»."""
    stages = {e["id"]: e for e in item["etapas"]}
    start = stages[ids[0]]["salida"]
    stops = [{"nombre": start["nombre"], "dibujo": start["dibujo"], "lon": start["lon"], "lat": start["lat"], "km": 0.0, "sello": False}]
    done = 0.0
    for sid in ids:
        towns, scale = stages[sid]["pueblos"], lengths[sid] / stages[sid]["km"]
        stops += [{"nombre": p["nombre"], "dibujo": p["dibujo"], "lon": p["lon"], "lat": p["lat"], "km": round(done + p["km"] * scale, 1),
                   "sello": i == len(towns) - 1} for i, p in enumerate(towns)]
        done += lengths[sid]
    stops[-1]["km"] = total
    ahead = None if state == "llegada" else next((s for s in stops if s["sello"] and s["km"] > km + 1e-6), None)
    return {"estado": state, "pais": item["pais"], "viaje": item["nombre"], "origen": {"nombre": stops[0]["nombre"]},
            "meta": {"nombre": stops[-1]["nombre"]}, "grupo": group, "caminar": walking, "total": total, "km": km, "antes": before,
            "contar": sum(s["sello"] for s in stops) > NAMED_SEALS, "paradas": stops, "costa": item["mapa"]["costa"],
            "sigue": None if ahead is None else {"nombre": ahead["nombre"], "faltan": round(ahead["km"] - km, 1)},
            "faltan_meta": round(max(0.0, total - km), 1), "reparto": shares, "corredores": runners, "resto": rest,
            "escena_salida": _start_scene(item["pais"], start["id"]),
            "escena_llegada": stages[ids[-1]]["escena"] if state == "llegada" else None, "postal": postcard}


def _state(km: float) -> str:
    return "salida" if km < NOT_STARTED_KM else "camino"


def _piece_until(item: dict, stage: str) -> list:
    """The stages of the piece of `stage`, up to it."""
    ids = next(p["etapas"] for p in item["piezas"] if stage in p["etapas"])
    return ids[:ids.index(stage) + 1]


def _stamp(db, uid: int, zone: str, key: str, stage: str):
    """The person's stamp of that stage (either version), or None."""
    return db.scalar(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == zone, Sello.clave == key,
                                            Sello.ruta.in_([stage, stage + datos_viaje.SUFIJO_CAMINATA])).order_by(Sello.id.desc()))


def _finish(db, usuario, zone: str, key: str, stage: str | None) -> tuple[list, str | None]:
    """(what the person wears, the id of their postcard or None) of the arrival at `stage`; with no stage (a trip under way),
    what they wear now and no postcard."""
    stamp = None if stage is None else _stamp(db, usuario.id, zone, key, stage)
    if stamp is None:
        return vestuario.de_varias(db, [usuario.id], zone).get(usuario.id, []), None
    outfit = vestuario.puesto_el_dia(vestuario.colecciones_de(db, usuario.id, [zone])[zone], stamp.fecha)   # dressed as on that day
    return outfit, f"{zone}/{stamp.ruta}/{key}" if postales.con_postal(zone, stamp.ruta) else None


def personal(db, usuario, zone: str, stage: str | None, today, idioma: str) -> dict | None:
    """The summary of the person's own trip, or None when there is nothing they may see."""
    if not viajes_en_orden.persona_lo_tiene(usuario):
        return None
    trip = viaje_estado.viaje_de(db, usuario)
    if trip is None:
        return None
    item = viaje_etapas.estado(db, usuario, trip, today, idioma, (zone,), avisos=False, entregar=False)["viajes"][0]
    stages = {e["id"]: e for e in item["etapas"]}
    before = None
    if stage is None:
        if not item.get("resumen"):
            return None
        current = stages[item["ruta_actual"]]
        repeating = item["repite"] is not None   # a stage walked again is no part of the way to a goal: it is told alone
        if repeating:
            ids, total = [current["id"]], current["km"]
            km = round(min(current["km_hechos"], total), 1)
        else:
            ids, total, km = item["piezas"][item["pieza_actual"]]["etapas"], item["hoy"]["total"], item["hoy"]["km"]
        lengths = {sid: stages[sid]["km"] for sid in ids}
        walking = item["version"] == "caminar"
        if item["llego_meta"] and km < NOT_STARTED_KM:
            stage = item["ultima_llegada"]["id"]
        else:
            state = _state(km)
            if state == "camino":
                tramo = viaje_estado.tramo_abierto(db, trip)
                acts = viaje_estado._acts(db, usuario.id, tramo)
                before = viaje_estado._km_antes(acts, tramo, km, viaje_km.descuento_de(tramo, acts))
    if stage is not None:
        if stage not in stages or not stages[stage]["hecha"]:
            return None
        ids = _piece_until(item, stage)
        # each finished stage measures what its last lap did (walking is shorter); one delivered without a lap, what the stage measures today
        laps = {viaje_etapas.base_de(t.ruta): t for t in viaje_estado._tramos(db, trip) if orden.zone_of(t.ruta) == zone and t.cerrado}
        lengths = {sid: (laps[sid].km_ruta if sid in laps and laps[sid].km_ruta else stages[sid]["km"]) for sid in ids}
        total = km = round(sum(lengths.values()), 1)
        state, walking = "llegada", stage in laps and datos_viaje.es_caminata(laps[stage].ruta)
    outfit, postcard = _finish(db, usuario, zone, "p", stage)
    runners, rest, _, _ = postales.people(db, usuario, "p", zone, outfit)
    shares = [{"color": 1, "km": km, "nombre": postales.first_name(usuario) or None}]
    return armar(item, ids, lengths, state=state, km=km, total=total, shares=shares, runners=runners, rest=rest, group=False, walking=walking,
                 before=None if before is None else round(before, 1), postcard=postcard)


def _shares(data, tramos: list, total: float, km: float, uid: int) -> list:
    """The bar under the group's map: who is in and shares, most km first, with the colour of the map; the rest together as colour 0, last."""
    people, others, _ = viaje_grupo._personas(data, tramos, total, uid, km, 100.0 if km >= total else 0.0)
    active, colors = viaje_grupo._colores(data)
    names = {colors[i]: postales.first_name(u) for i, u in active.items() if i not in data.ocultos}   # never a full name or an e-mail address
    out = [{"color": p["color"], "km": p["km"], "nombre": names.get(p["color"]) or None} for p in sorted(people, key=lambda p: p["puesto"])]
    if others["km"] > 0:
        out.append({"color": 0, "km": others["km"], "nombre": None})
    return out


def group_summary(db, usuario, gid: int, zone: str, stage: str | None, today, idioma: str) -> dict | None:
    """The summary of a group's trip for a member, or None. The km and colours are those of the bar under its map (`viaje_grupo._aporte_orden`)."""
    found = grupos.propio(None, usuario, db, gid)
    if found is None or not viaje_etapas_grupo.tiene(found[0]):
        return None
    trip = viaje_grupo.viaje_de(db, gid)
    if trip is None:
        return None
    data = viaje_grupo._Datos(db, trip, gid, today, miembros=True, viewer=usuario.id)
    item = viaje_etapas_grupo.estado(db, trip, data, usuario, False, today, idioma, (zone,), avisos=False)["viajes"][0]
    stages = {e["id"]: e for e in item["etapas"]}
    tramos = [t for t in data.tramos if orden.zone_of(t.ruta) == zone]
    done_km = lambda ts: sum(max(0.0, data.km_vivo(t)) for t in ts)   # noqa: E731
    before = None
    if stage is None:
        if not item.get("resumen"):
            return None
        current = stages[item["ruta_actual"]]
        lap = viaje_grupo._de_la_ruta(tramos, trip.ruta, "ida")
        if current["hecha"]:   # walked again (or a new lap of the whole trip): told alone, as the bar does
            ids, total, lengths, shown = [current["id"]], round(current["km"], 1), {current["id"]: current["km"]}, lap
        else:
            way = viaje_etapas_grupo.de_la_meta(item, data, tramos, lap, current["pieza"])
            ids, total, shown = list(way["etapas"]), round(way["total"], 1), way["tramos"]
            lengths = {sid: done_km(ts) if stages[sid]["hecha"] and sid != current["id"] else stages[sid]["km"] for sid, ts in way["etapas"].items()}
        km = round(min(done_km(shown), total), 1)
        walking = datos_viaje.es_caminata(trip.ruta)
        if item["llego_meta"] and km < NOT_STARTED_KM:
            stage = item["ultima_llegada"]["id"]
        else:
            state = _state(km)
            if state == "camino":
                before = viaje_grupo._km_antes(data, shown, km)
    if stage is not None:
        if stage not in stages or not stages[stage]["hecha"]:
            return None
        ids = _piece_until(item, stage)
        until = {**item, "ruta_actual": None, "etapas": [e for e in item["etapas"] if e["id"] in ids]}
        way = viaje_etapas_grupo.de_la_meta(until, data, tramos, [], stages[stage]["pieza"])
        # a finished stage measures what was really done in it; one nobody's km are known of is left out, unless it is the one asked for
        lengths = {sid: done_km(ts) if stages[sid]["hecha"] else stages[sid]["km"] for sid, ts in way["etapas"].items()}
        lengths.setdefault(stage, stages[stage]["km"])
        ids, shown = [sid for sid in ids if sid in lengths], way["tramos"]
        total = km = round(sum(lengths.values()), 1)
        state = "llegada"
        walking = any(datos_viaje.es_caminata(t.ruta) for t in way["etapas"].get(stage, [])[-1:])
    key = f"g{gid}"
    km_of: dict[int, float] = {}
    for t in shown:
        km_of[t.usuario_id] = km_of.get(t.usuario_id, 0.0) + max(0.0, data.km_vivo(t))
    data.fotos = perfil.urls_foto(db, [usuario.id])
    shares = _shares(data, shown, total, km, usuario.id) if shown else [{"color": 0, "km": km, "nombre": None}]
    outfit, postcard = _finish(db, usuario, zone, key, stage)
    runners, rest, _, _ = postales.people(db, usuario, key, zone, outfit, km_of)
    return armar(item, ids, lengths, state=state, km=km, total=total, shares=shares, runners=runners, rest=rest, group=True, walking=walking,
                 before=None if before is None else round(before, 1), postcard=postcard)


def _answer(request: Request, usuario, db, pais: str, etapa: str | None, gid: int | None = None) -> JSONResponse:
    """The same 404 for everything that is not the person's to see."""
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401, headers=_NO_CACHE)
    out = None
    if pais in orden.TRIPS:
        today = viaje_grupo.hoy_de(request, db, usuario)
        stage = viaje_etapas.base_de(etapa) if etapa else None
        args = (pais, stage, today, request.state.idioma)
        out = personal(db, usuario, *args) if gid is None else group_summary(db, usuario, gid, *args)
    if out is None:
        return JSONResponse({"error": "no_summary"}, status_code=404, headers=_NO_CACHE)
    return JSONResponse(out, headers=_NO_CACHE)


@router.get("/api/viaje/resumen")
def ver(request: Request, pais: str = "", etapa: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return _answer(request, usuario, db, pais, etapa)


@router.get("/api/grupos/{gid}/viaje/resumen")
def ver_grupo(gid: int, request: Request, pais: str = "", etapa: str | None = None, usuario=Depends(actual), db=Depends(get_db)):
    return _answer(request, usuario, db, pais, etapa, gid)
