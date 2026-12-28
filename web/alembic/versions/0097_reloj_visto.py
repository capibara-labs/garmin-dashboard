"""The phone app can read this person's watch workouts: usuarios.tube_watch_seen_at (offers to disconnect the GitHub copy).

Revision ID: 0097
Revises: 0096
"""
import sqlalchemy as sa
from alembic import op

revision = "0097"
down_revision = "0096"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.add_column(sa.Column("tube_watch_seen_at", sa.DateTime()))


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as b:
        b.drop_column("tube_watch_seen_at")
