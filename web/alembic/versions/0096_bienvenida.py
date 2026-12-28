"""The first-start welcome: usuarios.bienvenida_pendiente (false for every account that already exists).

Revision ID: 0096
Revises: 0095
"""
import sqlalchemy as sa
from alembic import op

revision = "0096"
down_revision = "0095"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("bienvenida_pendiente", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("bienvenida_pendiente")
