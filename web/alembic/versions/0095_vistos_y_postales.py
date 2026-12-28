"""Seen things on the account (vistos table) and the postcard columns of stamps and places.

Revision ID: 0095
Revises: 0094
"""
import sqlalchemy as sa
from alembic import op

revision = "0095"
down_revision = "0094"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vistos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("clave", sa.String(100), nullable=False),
        sa.Column("primera", sa.Date(), nullable=False),
        sa.Column("cerrada", sa.Date()),
        sa.Column("valor", sa.String(60)),
        sa.Column("actualizado", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("usuario_id", "clave"),
    )
    op.create_index("ix_vistos_usuario_id", "vistos", ["usuario_id"])
    for table in ("sellos", "pasos_lugar"):
        with op.batch_alter_table(table) as b:
            b.add_column(sa.Column("postal_desde", sa.Date()))
            b.add_column(sa.Column("postal_avisada", sa.Boolean()))


def downgrade() -> None:
    for table in ("sellos", "pasos_lugar"):
        with op.batch_alter_table(table) as b:
            b.drop_column("postal_avisada")
            b.drop_column("postal_desde")
    op.drop_index("ix_vistos_usuario_id", table_name="vistos")
    op.drop_table("vistos")
