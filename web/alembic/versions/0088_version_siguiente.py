"""viajes.version_siguiente: ordered trips, running/walking can only change when a stage starts. Asking for the other version with km already
done in the stage under way is saved here and applies to the next stage. Nullable; null = nothing pending.

Revision ID: 0088
Revises: 0087
"""
import sqlalchemy as sa
from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("viajes") as b:
        b.add_column(sa.Column("version_siguiente", sa.String(8)))


def downgrade() -> None:
    with op.batch_alter_table("viajes") as b:
        b.drop_column("version_siguiente")
