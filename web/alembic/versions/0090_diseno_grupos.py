"""diseno_grupos: per-person test switch for the redesigned group screens (Chats tab, map-first group). Off (NULL) for everyone.

Revision ID: 0090
Revises: 0089
"""
import sqlalchemy as sa
from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("diseno_grupos", sa.Boolean()))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("diseno_grupos")
