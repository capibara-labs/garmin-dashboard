"""registros_pendientes: the same two columns as codigos_login (0091), for whoever is signing up.

Revision ID: 0092
Revises: 0091
"""
import sqlalchemy as sa
from alembic import op

revision = "0092"
down_revision = "0091"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("registros_pendientes") as b:
        b.add_column(sa.Column("navegador", sa.String(64)))
        b.add_column(sa.Column("intentos_ajenos", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("registros_pendientes") as b:
        b.drop_column("intentos_ajenos")
        b.drop_column("navegador")
