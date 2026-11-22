"""Create cost_estimates table and enable PostgreSQL RLS policy.

Revision ID: 0033
Revises: 0032
Create Date: 2026-11-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_USER_DIRECT = f"{_BYPASS} OR user_id = {_CUR_USER}"


def upgrade() -> None:
    """Create cost_estimates table and PG tenant isolation policy."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    op.create_table(
        "cost_estimates",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("user_id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=True),
        sa.Column("min_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("likely_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("max_usd", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("actual_usd", sa.Numeric(precision=12, scale=6), nullable=True),
        sa.Column("drivers", json_type, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_cost_estimates"),
        sa.CheckConstraint(
            "min_usd >= 0 AND likely_usd >= min_usd AND max_usd >= likely_usd",
            name="ck_cost_estimates_range_order",
        ),
        sa.CheckConstraint(
            "actual_usd IS NULL OR actual_usd >= 0",
            name="ck_cost_estimates_actual_nonneg",
        ),
    )
    op.create_index("ix_cost_estimates_task_id", "cost_estimates", ["task_id"])
    op.create_index(
        "ix_cost_estimates_user_created",
        "cost_estimates",
        ["user_id", "created_at"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE cost_estimates ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE cost_estimates FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_cost_estimates ON cost_estimates "
            f"USING ({_USER_DIRECT}) WITH CHECK ({_USER_DIRECT})"
        )


def downgrade() -> None:
    """Drop PG RLS policy and cost_estimates table."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_cost_estimates ON cost_estimates"
        )
        op.execute("ALTER TABLE cost_estimates DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_cost_estimates_user_created", table_name="cost_estimates")
    op.drop_index("ix_cost_estimates_task_id", table_name="cost_estimates")
    op.drop_table("cost_estimates")
