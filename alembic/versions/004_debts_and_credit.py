"""add debts and credit_card_expenses tables, update monthly_summary

Revision ID: 004
Revises: 003
Create Date: 2026-06-05
"""
from alembic import op
import sqlalchemy as sa

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None

_VIEW_NAME = "monthly_summary"

_CREATE_VIEW = """
CREATE VIEW monthly_summary AS
SELECT
    m.id,
    m.year,
    m.month,
    to_char(make_date(m.year, m.month, 1)::timestamptz, 'FMMonth YYYY') AS periodo,
    COALESCE(inc.total_ingresos,  0) AS total_ingresos,
    COALESCE(exp.gastos_fijos,    0) AS gastos_fijos,
    COALESCE(exp.gastos_adicionales, 0) AS gastos_adicionales,
    COALESCE(exp.total_gastos,    0) AS total_gastos,
    COALESCE(deb.total_deudas,    0) AS total_deudas,
    COALESCE(cc.total_tarjeta,    0) AS total_tarjeta,
    (
        COALESCE(inc.total_ingresos,  0)
      - COALESCE(exp.total_gastos,    0)
      - COALESCE(deb.total_deudas,    0)
      - COALESCE(cc.total_tarjeta,    0)
    ) AS ahorro
FROM months m
LEFT JOIN (
    SELECT month_id, SUM(amount) AS total_ingresos
    FROM incomes GROUP BY month_id
) inc ON inc.month_id = m.id
LEFT JOIN (
    SELECT
        month_id,
        SUM(CASE WHEN expense_type = 'fixed'::expense_type_enum
                 THEN amount ELSE 0 END) AS gastos_fijos,
        SUM(CASE WHEN expense_type = 'additional'::expense_type_enum
                 THEN amount ELSE 0 END) AS gastos_adicionales,
        SUM(amount) AS total_gastos
    FROM expenses GROUP BY month_id
) exp ON exp.month_id = m.id
LEFT JOIN (
    SELECT m2.id AS month_id, SUM(d.monthly_amount) AS total_deudas
    FROM months m2
    JOIN debts d
      ON d.active = TRUE
     AND make_date(m2.year, m2.month, 1) BETWEEN d.start_date AND d.end_date
    GROUP BY m2.id
) deb ON deb.month_id = m.id
LEFT JOIN (
    SELECT month_id, SUM(amount) AS total_tarjeta
    FROM credit_card_expenses GROUP BY month_id
) cc ON cc.month_id = m.id
ORDER BY m.year, m.month
"""

_OLD_VIEW = """
CREATE VIEW monthly_summary AS
SELECT
    m.id,
    m.year,
    m.month,
    to_char(make_date(m.year, m.month, 1)::timestamptz, 'FMMonth YYYY') AS periodo,
    COALESCE(inc.total_ingresos, 0) AS total_ingresos,
    COALESCE(exp.gastos_fijos,   0) AS gastos_fijos,
    COALESCE(exp.gastos_adicionales, 0) AS gastos_adicionales,
    COALESCE(exp.total_gastos,   0) AS total_gastos,
    (COALESCE(inc.total_ingresos, 0) - COALESCE(exp.total_gastos, 0)) AS ahorro
FROM months m
LEFT JOIN (
    SELECT month_id, SUM(amount) AS total_ingresos
    FROM incomes GROUP BY month_id
) inc ON inc.month_id = m.id
LEFT JOIN (
    SELECT
        month_id,
        SUM(CASE WHEN expense_type = 'fixed'::expense_type_enum
                 THEN amount ELSE 0 END) AS gastos_fijos,
        SUM(CASE WHEN expense_type = 'additional'::expense_type_enum
                 THEN amount ELSE 0 END) AS gastos_adicionales,
        SUM(amount) AS total_gastos
    FROM expenses GROUP BY month_id
) exp ON exp.month_id = m.id
ORDER BY m.year, m.month
"""


def upgrade() -> None:
    op.create_table(
        "debts",
        sa.Column("id",             sa.Integer(),     primary_key=True, autoincrement=True),
        sa.Column("name",           sa.String(200),   nullable=False),
        sa.Column("monthly_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("start_date",     sa.Date(),        nullable=False),
        sa.Column("end_date",       sa.Date(),        nullable=False),
        sa.Column("active",         sa.Boolean(),     nullable=False, server_default="true"),
        sa.Column("created_at",     sa.DateTime(),    nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "credit_card_expenses",
        sa.Column("id",          sa.Integer(),     primary_key=True, autoincrement=True),
        sa.Column("month_id",    sa.Integer(),     sa.ForeignKey("months.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("description", sa.String(300),   nullable=False),
        sa.Column("amount",      sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at",  sa.DateTime(),    nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.execute(f"DROP VIEW IF EXISTS {_VIEW_NAME}")
    op.execute(_CREATE_VIEW)


def downgrade() -> None:
    op.execute(f"DROP VIEW IF EXISTS {_VIEW_NAME}")
    op.execute(_OLD_VIEW)
    op.drop_table("credit_card_expenses")
    op.drop_table("debts")
