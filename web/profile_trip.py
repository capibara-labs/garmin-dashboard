"""What the profile of a person says about their trip and passport, for somebody else (`GET /api/juntos/persona/<id>`).

READ ONLY: it never delivers stamps, prizes or notices on behalf of the person looked at (no `revisar`, no `viaje_de` that switches things off).
Every number comes from the engine the person's own screens use: the km of the trip (`viaje_estado.km_actual`, or the group's `_Datos.km_vivo`
over the tramos of the lap under way) and the stamps (`viaje._sello`, the passport's own builder; only a short list of its keys goes out).
Never: names, faces or group names of people the viewer cannot see, ids of groups, scenes, outfits «of that day» or the text of a stamp.
"""
from datetime import date

import sqlalchemy as sa
from fastapi import Request
from sqlalchemy.orm import Session

import viaje as datos_viaje
from viaje import orden

from . import lecturas, viaje as viaje_web, viaje_estado, viaje_etapas, viaje_etapas_grupo, viaje_grupo, viaje_largo, viajes_en_orden
from .modelos import Grupo, MiembroGrupo, Usuario, Viaje, ViajeTramo

MAX_STAMPS = 60
STAMP_KEYS = ("nombre", "hecho", "fecha", "dibujo", "nivel", "tinta", "modo", "meta", "grupo", "numero", "dorado")


def _last_move(db: Session, viaje: Viaje) -> tuple:
    """When the trip last moved: its newest tramo (a trip with none sorts last)."""
    creado = db.scalar(sa.select(sa.func.max(ViajeTramo.creado)).where(ViajeTramo.viaje_id == viaje.id))
    return (creado is not None, creado, viaje.id)


def _personal(db: Session, owner: Usuario) -> Viaje | None:
    viaje = db.scalar(sa.select(Viaje).where(Viaje.usuario_id == owner.id, Viaje.ruta.is_not(None)))
    if viaje is not None and viaje.pais in orden.TRIPS and not viajes_en_orden.persona_lo_tiene(owner):
        return None   # the person's own screens hide an ordered trip while the switch is off
    return viaje


def _groups(db: Session, owner: Usuario) -> list[tuple[Viaje, Grupo]]:
    return list(db.execute(sa.select(Viaje, Grupo).join(Grupo, Grupo.id == Viaje.grupo_id).join(MiembroGrupo, MiembroGrupo.grupo_id == Grupo.id)
                           .where(MiembroGrupo.usuario_id == owner.id, MiembroGrupo.pausado.is_(False), Grupo.directo.is_(False),
                                  Viaje.ruta.is_not(None))).all())


def _result(request: Request, viaje: Viaje, route: dict, km: float, group_name: str | None) -> dict:
    idioma = request.state.idioma
    pais = datos_viaje.cargar(viaje.pais, idioma)
    sentido = viaje_estado.sentido_de(viaje)
    _, seen = viaje_web._lado(pais, route, sentido)   # as it reads going that way: back, the route leads to where it started
    km = min(km, route["km"])
    return {"zona": pais["nombre"], "zona_id": viaje.pais, "rumbo": seen["paradas"][-1]["nombre"], "km": round(km, 1), "de": round(route["km"], 1),
            "grupo": group_name}


def _of_the_piece(request: Request, viaje: Viaje, card: dict, group_name: str | None) -> dict:
    """An ordered trip as its own screens say it: the goal is the end of the piece under way and the km are the piece's (`card` = the one of
    `viaje_etapas._hoy`, the same that feeds the bar of Viajes), not those of the stage."""
    pais = datos_viaje.cargar(viaje.pais, request.state.idioma)
    return {"zona": pais["nombre"], "zona_id": viaje.pais, "rumbo": card["ruta"], "km": round(card["km"], 1), "de": round(card["total"], 1), "grupo": group_name}


def _ordered_card(db: Session, request: Request, owner: Usuario, viaje: Viaje, grupo: Grupo | None) -> dict | None:
    """The card of the piece of an ordered trip under way (read only: no arrival check, no notices), or None if it is not an ordered one."""
    if not viaje_etapas.es_orden(viaje):
        return None
    hoy = viaje_grupo.hoy_de(request, db, owner)
    idioma = request.state.idioma
    if grupo is None:
        return viaje_etapas.estado(db, owner, viaje, hoy, idioma, (viaje.pais,), avisos=False)["viajes"][0]["hoy"]
    if not viaje_etapas_grupo.tiene(grupo):
        return None
    data = viaje_grupo._Datos(db, viaje, grupo.id)
    return viaje_etapas_grupo.estado(db, viaje, data, owner, False, hoy, idioma, (viaje.pais,), avisos=False)["viajes"][0]["hoy"]


def trips_of(db: Session, request: Request, viewer: Usuario, owner: Usuario) -> list[dict]:
    """[{zona, zona_id, rumbo, km, de, grupo}] of every trip under way of the person (their own and those of their groups), the one that moved last
    first. `grupo` (its name) only when the viewer is in that group too; of a group trip somebody outside it gets the route and the progress, nothing
    about the other members."""
    options = []   # [(last move, viaje, group)]
    own = _personal(db, owner)
    if own is not None:
        options.append((_last_move(db, own), own, None))
    for viaje, grupo in _groups(db, owner):
        options.append((_last_move(db, viaje), viaje, grupo))
    ids = [grupo.id for _, _, grupo in options if grupo is not None]
    shared = set(db.scalars(sa.select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == viewer.id, MiembroGrupo.grupo_id.in_(ids)))) if ids else set()
    out = []
    for _, viaje, grupo in sorted(options, key=lambda o: o[0], reverse=True):
        card = _ordered_card(db, request, owner, viaje, grupo)
        if card is not None:
            out.append(_of_the_piece(request, viaje, card, grupo.nombre if grupo is not None and grupo.id in shared else None))
            continue
        if grupo is None:
            t = viaje_estado.tramo_abierto(db, viaje)
            route = viaje_largo.de_tramo(viaje.pais, t, False, request.state.idioma) if t is not None else None
            if route is not None:
                out.append(_result(request, viaje, route, viaje_estado.km_actual(db, owner, viaje), None))
            continue
        data = viaje_grupo._Datos(db, viaje, grupo.id)
        lap = viaje_grupo._de_la_ruta(data.tramos, viaje.ruta, viaje_estado.sentido_de(viaje))
        route = viaje_largo.de_tramo(viaje.pais, lap[-1], True, request.state.idioma) if lap else None
        if route is not None:
            out.append(_result(request, viaje, route, sum(data.km_vivo(x) for x in lap), grupo.nombre if grupo.id in shared else None))
    return out


def _rows(db: Session, owner: Usuario) -> tuple[list, dict[int, int]]:
    """(the stamps of the person the passport lists, newest first, {stamp id: return trips it takes over from the old one}): same rules as
    `viaje.pasaporte`."""
    filas = list(lecturas.sellos_de(db, owner.id))
    visibles = viaje_web.zonas_del_pasaporte(owner, filas)
    repetidos, heredados = viaje_web._repetidos_del_viejo(filas, visibles) if viajes_en_orden.persona_lo_tiene(owner) else (set(), {})
    solo_ganados = set(visibles) - set(viaje_web.zonas_del_pasaporte(owner))
    filas = [f for f in filas if f.id not in repetidos and f.pais in visibles and (f.pais not in solo_ganados or f.clave != "p")]
    return sorted(filas, key=lambda f: (f.fecha, f.id), reverse=True), heredados


def stamps_of(db: Session, request: Request, viewer: Usuario, owner: Usuario, today: date | None = None) -> tuple[list[dict], int]:
    """The earned stamps of the person (not the gold zone ones: the passport's total does not count them), newest first, at most `MAX_STAMPS`, each
    with the keys `selloSVG` paints, and how many there are in all. A group stamp is just «group» (the octagon): no faces, no group id, and its name only for who is in that group."""
    today = today or date.today()
    idioma = request.state.idioma
    todas, heredados = _rows(db, owner)
    filas = todas[:MAX_STAMPS]
    if not filas:
        return [], 0
    group_ids = {int(f.clave[1:]) for f in filas if f.clave[:1] == "g" and f.clave[1:].isdigit()}
    viewers = set(db.scalars(sa.select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == viewer.id, MiembroGrupo.grupo_id.in_(group_ids)))) \
        if group_ids else set()
    names = {gid: nombre for gid, nombre in db.execute(sa.select(Grupo.id, Grupo.nombre).where(Grupo.id.in_(viewers)))} if viewers else {}
    paises: dict[str, dict] = {}
    out = []
    for n, f in enumerate(filas):
        pais = paises.setdefault(f.pais, datos_viaje.cargar(f.pais, idioma))
        group = f.clave != "p"
        route = (datos_viaje.ruta_de(f.pais, f.ruta, grupo=True, idioma=idioma) if group else None) or datos_viaje.ruta_de(f.pais, f.ruta, idioma=idioma)
        gid = int(f.clave[1:]) if group and f.clave[1:].isdigit() else None
        x = viaje_web._sello(request, pais, route, f.ruta, f, today, grupo=group, nombre_grupo=names.get(gid), regresos_heredados=heredados.get(f.id, 0))
        item = {k: x[k] for k in STAMP_KEYS if k in x}
        item["id"] = f"{f.pais}/{f.ruta}/{n}"   # unique in the list; no group id
        if group and gid in viewers:
            item["grupo_nombre"] = names.get(gid, "")
        out.append(item)
    return out, len(todas)
