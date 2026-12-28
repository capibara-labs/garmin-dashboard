"""Quién puede ver o editar a quién. TODA consulta de datos de una persona pasa por estas dos funciones."""
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from .modelos import Amistad, Coach, MiembroGrupo, Usuario


def _es_coach(db: Session, actor: Usuario, atleta_id: int) -> bool:
    """A deleted account, or one merged into another, has no coach any more."""
    return db.scalar(select(Coach.id).join(Usuario, Usuario.id == Coach.atleta_id).where(
        Coach.atleta_id == atleta_id, Coach.coach_id == actor.id, Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None))) is not None


def puede_ver(db: Session, actor: Usuario | None, atleta_id: int) -> bool:
    """Dueño o coach vigente. El admin NO ve dashboards ajenos si no es su coach."""
    if actor is None or actor.borrado is not None:
        return False
    return actor.id == atleta_id or _es_coach(db, actor, atleta_id)


def puede_editar(db: Session, actor: Usuario | None, atleta_id: int) -> bool:
    """Un solo nivel de coach: ver y editar. Hoy es lo mismo que ver."""
    return puede_ver(db, actor, atleta_id)


def es_miembro(db: Session, actor: Usuario | None, grupo_id: int) -> bool:
    if actor is None or actor.borrado is not None:
        return False
    return db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == grupo_id,
                                                   MiembroGrupo.usuario_id == actor.id)) is not None


def mismo_grupo(db: Session, actor: Usuario | None, otro_id: int) -> bool:
    """G2: comparten al menos un grupo (solo para nombre y foto; el avance depende además de `pausado`)."""
    if actor is None or actor.borrado is not None:
        return False
    if actor.id == otro_id:
        return True
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == actor.id)
    return db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.usuario_id == otro_id,
                                                   MiembroGrupo.grupo_id.in_(mios)).limit(1)) is not None


def _amigo_vivo(u: Usuario) -> bool:
    """A friend only counts while the account is live: not deleted, merged or suspended."""
    return u.borrado is None and u.fusionada_en is None and u.suspendido is None


def son_amigos(db: Session, actor: Usuario | None, otro_id: int) -> bool:
    """Accepted friendship between `actor` and `otro_id` (a live account on the other side)."""
    if actor is None or actor.borrado is not None or actor.id == otro_id:
        return False
    a, b = sorted((actor.id, otro_id))
    estado = db.scalar(select(Amistad.estado).where(Amistad.a_id == a, Amistad.b_id == b))
    otro = db.get(Usuario, otro_id) if estado == "aceptada" else None
    return otro is not None and _amigo_vivo(otro)


def amigos_de(db: Session, actor_id: int, ids=None) -> set[int]:
    """Ids of the live accepted friends of `actor_id` (only among `ids` when given): one query for the lot."""
    q = select(Usuario.id).join(Amistad, or_(and_(Amistad.a_id == actor_id, Amistad.b_id == Usuario.id),
                                              and_(Amistad.b_id == actor_id, Amistad.a_id == Usuario.id)))
    q = q.where(Amistad.estado == "aceptada", Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None), Usuario.suspendido.is_(None))
    if ids is not None:
        q = q.where(Usuario.id.in_(list(ids)))
    return set(db.scalars(q))


def puede_ver_social(db: Session, actor: Usuario | None, dueno_id: int) -> bool:
    """LA regla de «quién ve a quién» en lo social: uno mismo, grupo en común o amistad aceptada. Todo lo demás pasa por aquí.
    No da acceso a actividades ni plan: eso lo deciden los interruptores."""
    if actor is None or actor.borrado is not None:
        return False
    dueno = db.get(Usuario, dueno_id)
    if dueno is None or dueno.borrado is not None:
        return False
    return mismo_grupo(db, actor, dueno_id) or son_amigos(db, actor, dueno_id)


def ve_social(db: Session, actor: Usuario | None, ids) -> dict[int, Usuario]:
    """`puede_ver_social` para muchos a la vez: {id: Usuario} solo de los que sí (tres consultas, no una por persona)."""
    ids = set(ids)
    if actor is None or actor.borrado is not None or not ids:
        return {}
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == actor.id)
    si = set(db.scalars(select(MiembroGrupo.usuario_id).where(MiembroGrupo.usuario_id.in_(ids), MiembroGrupo.grupo_id.in_(mios))))
    si |= amigos_de(db, actor.id, ids)
    si |= ids & {actor.id}
    return {u.id: u for u in db.scalars(select(Usuario).where(Usuario.id.in_(si), Usuario.borrado.is_(None)))} if si else {}


def atletas_de(db: Session, actor: Usuario | None, ids) -> set[int]:
    """De `ids`, de quiénes `actor` es coach (con `ve_social`, la parte en lote de `puede_ver_actividades` y `puede_ver_plan`)."""
    ids = set(ids)
    if actor is None or actor.borrado is not None or not ids:
        return set()
    return set(db.scalars(select(Coach.atleta_id).where(Coach.coach_id == actor.id, Coach.atleta_id.in_(ids))))


def puede_ver_actividades(db: Session, actor: Usuario | None, dueno_id: int) -> bool:
    """Sus actividades una por una: él mismo, su coach, o alguien de un grupo en común si compartir_actividades está encendido."""
    if puede_ver(db, actor, dueno_id):
        return True
    return puede_ver_social(db, actor, dueno_id) and bool(db.get(Usuario, dueno_id).compartir_actividades)


def puede_ver_plan(db: Session, actor: Usuario | None, dueno_id: int) -> bool:
    """Su calendario de plan: él mismo, su coach, o alguien de un grupo en común si compartir_plan está encendido."""
    if puede_ver(db, actor, dueno_id):
        return True
    return puede_ver_social(db, actor, dueno_id) and bool(db.get(Usuario, dueno_id).compartir_plan)
