"""V1 «Km de toda la vida»: data access for the block of the trip page (docs/PLAN_VIAJES_EN_ORDEN.md). Only with the ordered-trips switch on.

Reuses `viaje_km.con_clase` (Garmin + by hand + phone sources, the same de-duplication and run/walk classes the trips use), so a lifetime
number never counts an activity twice. Queries added: person = 2 (activities) + 1 (the announced badge); group = 0 (reuses the tramos the trip already loaded).
The badge announced is kept in `avisos_ocultos` (`km_vida`, the level in `huella`): it dies with the account like any other notice.
"""
from sqlalchemy.orm import Session

from dashboard import km_vida as regla

from . import viaje_km, viajes_en_orden
from .modelos import AvisoOculto, Usuario

AVISO = "km_vida"


def _anunciada(db: Session, uid: int) -> int:
    fila = db.get(AvisoOculto, (uid, AVISO))
    return int(fila.huella) if fila is not None and fila.huella.isdigit() else 0


def totales_de(db: Session, uid: int) -> tuple[float, float]:
    """(running km, walking km) of the person's whole life: the one rule every screen uses (the profile of somebody else reads it too: it writes nothing)."""
    return regla.totales(viaje_km.con_clase(db, [uid], regla.EMPIEZA)[uid])


def total_de(db: Session, uid: int) -> float:
    """Running + walking km of the person's whole life, one decimal. Read only."""
    correr, caminar = totales_de(db, uid)
    return round(correr + caminar, 1)


def de_persona(db: Session, usuario: Usuario) -> dict | None:
    """The block of the person, or None when the switch is off (nothing is read then). Marks the new badge as announced: the answer carries it
    once (`nueva`), also when several were passed (the highest), and turning the switch off and on repeats nothing."""
    if not viajes_en_orden.persona_lo_tiene(usuario):
        return None
    correr, caminar = totales_de(db, usuario.id)
    total = round(correr + caminar, 1)
    nueva = regla.nueva_insignia(total, _anunciada(db, usuario.id))
    if nueva:
        fila = db.get(AvisoOculto, (usuario.id, AVISO))
        if fila is None:
            db.add(AvisoOculto(usuario_id=usuario.id, aviso_id=AVISO, huella=str(nueva)))
        else:
            fila.huella = str(nueva)
        db.commit()
    return {"correr_km": correr, "caminar_km": caminar, "total_km": total, **regla.comparacion(total),
            "insignias": regla.insignias(total), **({"nueva": nueva} if nueva else {})}


def de_grupo(usuario: Usuario, d) -> dict | None:
    """The group's line for who looks, from the tramos `viaje_grupo._Datos` already loaded (0 extra queries): every tramo of the group's trip, closed
    (`km_fijo`) or open (as the trip screen counts it), all laps, old routes and ordered stages. None: switch off, or the group has no tramo yet."""
    if not viajes_en_orden.persona_lo_tiene(usuario):
        return None
    total = regla.total_grupo(d.km_vivo(t) for t in d.tramos)
    return None if total is None else {"total_km": total}
