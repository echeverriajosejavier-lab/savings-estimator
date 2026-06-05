"""add manual_savings_records table

Revision ID: 005
Revises: 004
Create Date: 2026-06-05
"""
from alembic import op
import sqlalchemy as sa

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "manual_savings_records",
        sa.Column("id",               sa.Integer(),      primary_key=True, autoincrement=True),
        sa.Column("month_id",         sa.Integer(),      sa.ForeignKey("months.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("recorded_savings", sa.Numeric(14, 2), nullable=False),
        sa.Column("note",             sa.String(500),    nullable=True),
        sa.Column("created_at",       sa.DateTime(),     nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
    )


def downgrade() -> None:
    op.drop_table("manual_savings_records")
