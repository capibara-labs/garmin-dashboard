"""codigos_login: which browser asked for the code, and the wrong guesses made from any other one, counted apart.

Revision ID: 0091
Revises: 0090
"""
import sqlalchemy as sa
from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("codigos_login") as b:
        b.add_column(sa.Column("navegador", sa.String(64)))
        b.add_column(sa.Column("intentos_ajenos", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("codigos_login") as b:
        b.drop_column("intentos_ajenos")
        b.drop_column("navegador")
