"""The test switch «Diseño nuevo de grupos (prueba)», per person.

On for everybody since 2026-12-26 (`viajes_en_orden.PARA_TODOS`); an explicit False, set by the admin from /admin, keeps the old screens. With it off nothing here runs: no key, no query and no
text is added to any answer. With it on, Python decides what the redesigned group screens show:
- `ui.diseno_grupos` = {chats: [group ids, newest message first]} (data.json) and `meta` (the goal line) in each group of `ui.sencillo`;
- `aporte` in `GET /api/grupos/<id>/viaje`: who put how many km into the trip under way (the coloured bar and its sheet).
The site only paints these.
"""
from sqlalchemy.orm import Session

from dashboard import i18n, unidades

from . import viajes_en_orden
from .modelos import Usuario


def persona_lo_tiene(usuario: Usuario | None) -> bool:
    return usuario is not None and usuario.borrado is None and viajes_en_orden.encendido(usuario.diseno_grupos)


def poner(db: Session, ident: int, encendido: bool) -> Usuario | None:
    """Sets the switch on a person. None if they do not exist. Commits."""
    fila = db.get(Usuario, ident)
    if fila is None or fila.borrado is not None:
        return None
    fila.diseno_grupos = encendido
    db.commit()
    return fila


def orden_chats(grupo_ids: list[int], ultimos: dict) -> list[int]:
    """The chat list: newest last message first; groups with no message at the end, in the order given (`ultimos` = {group id: datetime})."""
    con = sorted((g for g in grupo_ids if g in ultimos), key=lambda g: ultimos[g], reverse=True)
    return con + [g for g in grupo_ids if g not in ultimos]


def meta_linea(tarjeta: dict | None, idioma: str = "es", unidad: str = "km") -> str:
    """The goal in one small line under the headline: «Meta: Bacalar, 178 km» (a classic route) or «Etapa 2 de 5 · Meta: Bacalar» (an ordered
    trip: its bar measures the stage). Empty when the group has no trip to show. Pure; `tarjeta` = one of `ui.viajes_grupo`."""
    t = tarjeta or {}
    if not t.get("ruta") or t.get("estado") not in ("en_camino", "llego"):
        return ""
    orden = t.get("orden")
    if orden:
        etapa = orden.get("etapa") or {}
        lugar = (orden.get("meta") or {}).get("nombre") or t["ruta"]
        return i18n.t("viaje.diseno.meta_etapa", idioma, n=etapa.get("n", 1), de=etapa.get("de", 1), lugar=lugar)
    km = round(unidades.distance(t.get("total") or 0, unidad, 1))
    return i18n.t("viaje.diseno.meta", idioma, lugar=t["ruta"], km=f"{km:d}", unidad=unidades.label(unidad))


def aporte(personas: list[dict], otros: dict, km: float, total: float, pct: float, mi_tarde: bool = False) -> dict:
    """What the coloured bar and its sheet paint: one entry per person in the colours and km of the trip (`viaje_grupo._personas`: only who
    is still in the group and not paused, the rest together as «Otros»), the km done and the length of what is measured."""
    return {"personas": personas, "otros": otros, "km": km, "total": total, "pct": pct, **({"mi_tarde": True} if mi_tarde else {})}
