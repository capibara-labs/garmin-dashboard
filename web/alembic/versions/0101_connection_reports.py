"""Where the «connect» path of each phone stands (docs/PLAN_CONECTAR.md section 6): one row per change of case."""
import sqlalchemy as sa
from alembic import op

revision = "0101"
down_revision = "0100"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connection_reports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plataforma", sa.String(10), nullable=False),
        sa.Column("elegida", sa.String(20), nullable=True),
        sa.Column("caso", sa.String(30), nullable=False),
        sa.Column("primero", sa.String(10), nullable=True),
        sa.Column("segundo", sa.String(10), nullable=True),
        sa.Column("motivo", sa.String(10), nullable=True),
        sa.Column("datos", sa.JSON, nullable=True),
        sa.Column("linea", sa.JSON, nullable=True),
        sa.Column("veces", sa.Integer, nullable=False, server_default="1"),
        sa.Column("creado", sa.DateTime, nullable=False),
        sa.Column("ultima", sa.DateTime, nullable=False),
    )
    op.create_index("ix_connection_reports_usuario_id", "connection_reports", ["usuario_id"])


def downgrade() -> None:
    op.drop_index("ix_connection_reports_usuario_id", table_name="connection_reports")
    op.drop_table("connection_reports")
