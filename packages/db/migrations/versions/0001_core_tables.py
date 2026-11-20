"""Create core users, tasks, messages, and steps tables.

Revision ID: 0001_core_tables
Revises:
Create Date: 2026-11-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_core_tables"
down_revision = None
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_MONEY = sa.Numeric(12, 6)
_ULID = sa.String(26)


def upgrade() -> None:
    """Create users, tasks, messages, and steps tables."""
    op.create_table(
        "users",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("plan_id", sa.String(64), nullable=False, server_default="free"),
        sa.Column("locale", sa.String(8), nullable=False, server_default="th"),
        sa.Column("role", sa.String(32), nullable=False, server_default="user"),
        sa.Column("oauth_provider", sa.String(32), nullable=True),
        sa.Column("oauth_subject", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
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
        sa.UniqueConstraint(
            "oauth_provider", "oauth_subject", name="uq_users_oauth_identity"
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "tasks",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False, server_default="fast"),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("budget_usd", _MONEY, nullable=False),
        sa.Column("budget_max_steps", sa.Integer(), nullable=False),
        sa.Column("budget_max_seconds", sa.Integer(), nullable=False),
        sa.Column("spent_usd", _MONEY, nullable=False),
        sa.Column("sandbox_id", _ULID, nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("share_token_hash", sa.String(128), nullable=True, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("budget_usd > 0", name="ck_tasks_budget_usd_positive"),
        sa.CheckConstraint(
            "budget_max_steps > 0", name="ck_tasks_budget_steps_positive"
        ),
        sa.CheckConstraint(
            "budget_max_seconds > 0", name="ck_tasks_budget_seconds_positive"
        ),
        sa.CheckConstraint("spent_usd >= 0", name="ck_tasks_spent_usd_non_negative"),
    )
    op.create_index(
        "ix_tasks_user_id_created_at_desc",
        "tasks",
        ["user_id", sa.text("created_at DESC")],
    )
    op.create_index("ix_tasks_status", "tasks", ["status"])

    op.create_table(
        "messages",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", _JSONB, nullable=False),
        sa.Column("attachments", _JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_messages_task_id_created_at", "messages", ["task_id", "created_at"]
    )

    op.create_table(
        "steps",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "parent_step_id",
            _ULID,
            sa.ForeignKey("steps.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True),
        sa.Column("tool", sa.String(128), nullable=False),
        sa.Column("args", _JSONB, nullable=False),
        sa.Column("result_ref", sa.String(512), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cost_usd", _MONEY, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("task_id", "seq", name="uq_steps_task_id_seq"),
        sa.UniqueConstraint(
            "task_id", "idempotency_key", name="uq_steps_task_id_idempotency_key"
        ),
        sa.CheckConstraint("seq >= 1", name="ck_steps_seq_positive"),
        sa.CheckConstraint("tokens_in >= 0", name="ck_steps_tokens_in_non_negative"),
        sa.CheckConstraint("tokens_out >= 0", name="ck_steps_tokens_out_non_negative"),
        sa.CheckConstraint("cost_usd >= 0", name="ck_steps_cost_usd_non_negative"),
    )
    op.create_index("ix_steps_task_id_seq", "steps", ["task_id", "seq"])


def downgrade() -> None:
    """Drop steps, messages, tasks, and users tables in dependency order."""
    op.drop_index("ix_steps_task_id_seq", table_name="steps")
    op.drop_table("steps")
    op.drop_index("ix_messages_task_id_created_at", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_tasks_status", table_name="tasks")
    op.drop_index("ix_tasks_user_id_created_at_desc", table_name="tasks")
    op.drop_table("tasks")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
