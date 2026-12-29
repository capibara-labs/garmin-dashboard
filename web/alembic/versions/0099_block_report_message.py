"""Blocking files a report: reportes.mensaje_id keeps the chat message the person blocked from.

Revision ID: 0099
Revises: 0098
"""
import sqlalchemy as sa
from alembic import op

revision = "0099"
down_revision = "0098"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("reportes") as b:
        b.add_column(sa.Column("mensaje_id", sa.Integer()))


def downgrade() -> None:
    with op.batch_alter_table("reportes") as b:
        b.drop_column("mensaje_id")
