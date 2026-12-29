"""What a person no longer sees: what they reported and everyone they blocked or who blocked them. Decided here, in Python, once;
chat, feed, profiles, groups, mentions and push all ask this module (never their own copy of the rule)."""
from dataclasses import dataclass, field

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..modelos import Bloqueo, Reporte


@dataclass
class Hidden:
    chat: set[int] = field(default_factory=set)       # chat message ids (reported as message or photo)
    comments: set[int] = field(default_factory=set)   # feed comment ids
    people: set[int] = field(default_factory=set)     # reported or blocked people (both directions of a block): nothing of theirs shows up
    blocked: set[int] = field(default_factory=set)    # only the blocks, in both directions (mentions, push)

    def message(self, m) -> bool:
        return m.id in self.chat or (m.autor_id is not None and m.autor_id in self.people)

    def comment(self, c) -> bool:
        return c.id in self.comments or c.autor_id in self.people


def blocked_with(db: Session, user_id: int) -> set[int]:
    """Ids of people this person blocked plus people who blocked them: neither sees the other's content."""
    out: set[int] = set()
    for a, b in db.execute(select(Bloqueo.bloqueador_id, Bloqueo.bloqueado_id).where(sa.or_(Bloqueo.bloqueador_id == user_id, Bloqueo.bloqueado_id == user_id))):
        out.add(b if a == user_id else a)
    return out


def shunned_by(db: Session, person_id: int) -> set[int]:
    """The other way round: ids of the people who must get nothing that names `person_id` (a block either way, or they reported them).
    Same answer as `person_id in hidden_for(db, x).people`, for all x at once."""
    reporters = select(Reporte.reportante_id).where(Reporte.tipo == "persona", Reporte.objetivo_id == person_id)
    return blocked_with(db, person_id) | set(db.scalars(reporters))


def hidden_for(db: Session, user_id: int) -> Hidden:
    """What this person reported or blocked. Read once per request (the answer is shared: callers only read it)."""
    from .. import lecturas
    return lecturas.recordar(db, ("hidden", user_id), lambda: _leer_hidden(db, user_id))


def _leer_hidden(db: Session, user_id: int) -> Hidden:
    """Reports and blocks in ONE query (a union): two separate ones were two round trips on nearly every request."""
    out = Hidden()
    reportes = select(sa.literal(0).label("k"), Reporte.tipo.label("t"), Reporte.objetivo_id.label("a"), sa.literal(None, sa.Integer).label("b")).where(
        Reporte.reportante_id == user_id)
    bloqueos = select(sa.literal(1), sa.literal(None, sa.String), Bloqueo.bloqueador_id, Bloqueo.bloqueado_id).where(
        sa.or_(Bloqueo.bloqueador_id == user_id, Bloqueo.bloqueado_id == user_id))
    for k, tipo, a, b in db.execute(reportes.union_all(bloqueos)):
        if k == 1:
            out.blocked.add(b if a == user_id else a)
        elif tipo in ("chat_mensaje", "chat_foto"):
            out.chat.add(a)
        elif tipo == "comentario":
            out.comments.add(a)
        elif tipo == "persona":
            out.people.add(a)
    out.people |= out.blocked
    return out
