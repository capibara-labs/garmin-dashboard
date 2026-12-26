"""fotos_perfil.huella: short content hash, so the photo address can carry `?v=<hash>` and be cached for a year.
Nullable; the backfill below fills the existing rows (the code also computes it on the fly when it is null).

Revision ID: 0089
Revises: 0088
"""
import hashlib

import sqlalchemy as sa
from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("fotos_perfil") as b:
        b.add_column(sa.Column("huella", sa.String(16)))
    conn = op.get_bind()
    fotos = sa.table("fotos_perfil", sa.column("usuario_id", sa.Integer), sa.column("contenido", sa.LargeBinary), sa.column("huella", sa.String))
    for uid, contenido in conn.execute(sa.select(fotos.c.usuario_id, fotos.c.contenido)).all():
        conn.execute(fotos.update().where(fotos.c.usuario_id == uid).values(huella=hashlib.sha256(contenido).hexdigest()[:12]))


def downgrade() -> None:
    with op.batch_alter_table("fotos_perfil") as b:
        b.drop_column("huella")
