"""sellos.relleno: the stamp was delivered by the backfill of an ordered trip (docs/PLAN_VIAJES_EN_ORDEN.md, C1): the person already had the stamp of
that place in the zone the ordered trip replaces. Nullable; null = an ordinary stamp. True = delivered, its single notice not shown yet; False = shown.

Revision ID: 0087
Revises: 0086
"""
import sqlalchemy as sa
from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sellos") as b:
        b.add_column(sa.Column("relleno", sa.Boolean()))


def downgrade() -> None:
    with op.batch_alter_table("sellos") as b:
        b.drop_column("relleno")
