"""Create plans, subscriptions, and append-only usage_ledger tables.

Revision ID: 0005_usage_plans
Revises: 0004_sandboxes
Create Date: 2026-11-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_usage_plans"
down_revision = "0004_sandboxes"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_MONEY = sa.Numeric(12, 6)
_ULID = sa.String(26)


def upgrade() -> None:
    """Create plans, subscriptions, and usage_ledger tables."""
    op.create_table(
        "plans",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("monthly_usd_quota", _MONEY, nullable=False),
        sa.Column("max_concurrent_tasks", sa.Integer(), nullable=False),
        sa.Column("max_task_usd", _MONEY, nullable=False),
        sa.Column("features", _JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "monthly_usd_quota >= 0", name="ck_plans_monthly_usd_quota_nonneg"
        ),
        sa.CheckConstraint(
            "max_concurrent_tasks >= 1", name="ck_plans_max_concurrent_tasks_pos"
        ),
        sa.CheckConstraint("max_task_usd >= 0", name="ck_plans_max_task_usd_nonneg"),
    )

    op.create_table(
        "subscriptions",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_id",
            sa.String(64),
            sa.ForeignKey("plans.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_event_id", sa.String(128), nullable=True, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    op.create_index("ix_subscriptions_plan_id", "subscriptions", ["plan_id"])
    op.create_index(
        "ix_subscriptions_user_status", "subscriptions", ["user_id", "status"]
    )

    op.create_table(
        "usage_ledger",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("tool", sa.String(128), nullable=True),
        sa.Column("amount_usd", _MONEY, nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cache_read_tokens", sa.Integer(), nullable=False),
        sa.Column("cache_write_tokens", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("amount_usd >= 0", name="ck_usage_ledger_amount_usd_nonneg"),
        sa.CheckConstraint(
            "tokens_in >= 0 AND tokens_out >= 0 "
            "AND cache_read_tokens >= 0 AND cache_write_tokens >= 0",
            name="ck_usage_ledger_tokens_nonneg",
        ),
    )
    op.create_index("ix_usage_ledger_task_id", "usage_ledger", ["task_id"])
    op.create_index(
        "ix_usage_ledger_user_created", "usage_ledger", ["user_id", "created_at"]
    )


def downgrade() -> None:
    """Drop usage_ledger, subscriptions, and plans tables."""
    op.drop_index("ix_usage_ledger_user_created", table_name="usage_ledger")
    op.drop_index("ix_usage_ledger_task_id", table_name="usage_ledger")
    op.drop_table("usage_ledger")
    op.drop_index("ix_subscriptions_user_status", table_name="subscriptions")
    op.drop_index("ix_subscriptions_plan_id", table_name="subscriptions")
    op.drop_index("ix_subscriptions_user_id", table_name="subscriptions")
    op.drop_table("subscriptions")
    op.drop_table("plans")
