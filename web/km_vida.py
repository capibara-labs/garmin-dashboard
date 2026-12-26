"""V1 «Km de toda la vida»: data access for the block of the trip page (docs/PLAN_VIAJES_EN_ORDEN.md). Only with the ordered-trips switch on.

Reuses `viaje_km.con_clase` (Garmin + by hand + phone sources, the same de-duplication and run/walk classes the trips use), so a lifetime
number never counts an activity twice. Queries added: person = 2 (activities) + 1 (the announced badge); group = 2 (all members at once).
The badge announced is kept in `avisos_ocultos` (`km_vida`, the level in `huella`): it dies with the account like any other notice.
"""
from sqlalchemy.orm import Session

from dashboard import km_vida as regla

from . import viaje_km, viajes_en_orden
from .modelos import AvisoOculto, MiembroGrupo, Usuario

AVISO = "km_vida"


def _anunciada(db: Session, uid: int) -> int:
    fila = db.get(AvisoOculto, (uid, AVISO))
    return int(fila.huella) if fila is not None and fila.huella.isdigit() else 0


def de_persona(db: Session, usuario: Usuario) -> dict | None:
    """The block of the person, or None when the switch is off (nothing is read then). Marks the new badge as announced: the answer carries it
    once (`nueva`), also when several were passed (the highest), and turning the switch off and on repeats nothing."""
    if not viajes_en_orden.persona_lo_tiene(usuario):
        return None
    actividades = viaje_km.con_clase(db, [usuario.id], regla.EMPIEZA)[usuario.id]
    correr, caminar = regla.totales(actividades)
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


def de_grupo(db: Session, usuario: Usuario, miembros: list[tuple[MiembroGrupo, Usuario]]) -> dict | None:
    """The group's line for who looks, or None: switch off, the viewer paused or not in the group, or too few members to keep numbers private
    (`regla.GRUPO_MINIMO`). Paused members do not count (the group trip leaves them out too)."""
    if not viajes_en_orden.persona_lo_tiene(usuario):
        return None
    activos = {u.id: regla.desde_de_miembro(m.unido) for m, u in miembros if not m.pausado}
    if usuario.id not in activos or len(activos) < regla.GRUPO_MINIMO:
        return None
    return regla.total_grupo(viaje_km.con_clase(db, list(activos), regla.EMPIEZA), activos)
