"""Chat like WhatsApp: quoted reply, edit time, change marker and photo album on chat_mensajes; pinned message on grupos.

Revision ID: 0093
Revises: 0092
"""
import sqlalchemy as sa
from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("chat_mensajes") as b:
        b.add_column(sa.Column("respuesta_a", sa.Integer()))
        b.add_column(sa.Column("editado", sa.DateTime()))
        b.add_column(sa.Column("cambiado", sa.DateTime()))
        b.add_column(sa.Column("album", sa.String(36)))
        b.create_index("ix_chat_grupo_cambiado", ["grupo_id", "cambiado"])
    with op.batch_alter_table("grupos") as b:
        b.add_column(sa.Column("chat_fijado", sa.Integer()))


def downgrade() -> None:
    with op.batch_alter_table("grupos") as b:
        b.drop_column("chat_fijado")
    with op.batch_alter_table("chat_mensajes") as b:
        b.drop_index("ix_chat_grupo_cambiado")
        b.drop_column("album")
        b.drop_column("cambiado")
        b.drop_column("editado")
        b.drop_column("respuesta_a")
