"""The app (package or bundle id) that wrote each phone-source activity (docs/PLAN_CONECTAR.md section 7)."""
import sqlalchemy as sa
from alembic import op

revision = "0100"
down_revision = "0099"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("actividades_manuales", sa.Column("app", sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column("actividades_manuales", "app")
