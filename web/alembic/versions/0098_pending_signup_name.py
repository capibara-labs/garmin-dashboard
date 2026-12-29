"""The name Sign in with Apple gives once, parked until the account is created: registros_pendientes.nombre / apellido.

Revision ID: 0098
Revises: 0097
"""
import sqlalchemy as sa
from alembic import op

revision = "0098"
down_revision = "0097"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("registros_pendientes") as b:
        b.add_column(sa.Column("nombre", sa.String(60)))
        b.add_column(sa.Column("apellido", sa.String(60)))


def downgrade() -> None:
    with op.batch_alter_table("registros_pendientes") as b:
        b.drop_column("apellido")
        b.drop_column("nombre")
