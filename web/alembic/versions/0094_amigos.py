"""Friends: amistades table, hidden direct chat container on grupos, direct mute on chat_leido, profile tagline on usuarios.

Revision ID: 0094
Revises: 0093
"""
import sqlalchemy as sa
from alembic import op

revision = "0094"
down_revision = "0093"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("frase", sa.String(80)))
    with op.batch_alter_table("grupos") as b:
        b.add_column(sa.Column("directo", sa.Boolean(), nullable=False, server_default=sa.false()))
    with op.batch_alter_table("chat_leido") as b:
        b.add_column(sa.Column("silenciado", sa.Boolean()))
    op.create_table(
        "amistades",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("a_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("b_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("pidio_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("estado", sa.String(10), nullable=False, server_default="pendiente"),
        sa.Column("creada", sa.DateTime(), nullable=False),
        sa.Column("respondida", sa.DateTime()),
        sa.Column("chat_id", sa.Integer(), sa.ForeignKey("grupos.id")),
        sa.UniqueConstraint("a_id", "b_id"),
        sa.CheckConstraint("a_id < b_id"),
    )
    op.create_index("ix_amistades_a_id", "amistades", ["a_id"])
    op.create_index("ix_amistades_b_id", "amistades", ["b_id"])


def downgrade() -> None:
    op.drop_index("ix_amistades_b_id", table_name="amistades")
    op.drop_index("ix_amistades_a_id", table_name="amistades")
    op.drop_table("amistades")
    with op.batch_alter_table("chat_leido") as b:
        b.drop_column("silenciado")
    with op.batch_alter_table("grupos") as b:
        b.drop_column("directo")
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("frase")
