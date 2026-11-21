"""Create schedules, job_runs, and triggers tables.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create schedules, job_runs, and triggers tables."""
    op.create_table(
        "schedules",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="user"),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("expr", sa.String(128), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("prompt", sa.Text(), nullable=True),
        sa.Column("template_id", _ULID, nullable=True),
        sa.Column(
            "misfire_policy", sa.String(24), nullable=False, server_default="skip"
        ),
        sa.Column("max_concurrent", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_schedules_due", "schedules", ["enabled", "next_run_at"])
    op.create_index(
        "ix_schedules_owner",
        "schedules",
        ["owner_type", "owner_id"],
    )

    op.create_table(
        "job_runs",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "schedule_id",
            _ULID,
            sa.ForeignKey("schedules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("fired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.UniqueConstraint(
            "schedule_id", "fired_at", name="uq_job_runs_schedule_fired_at"
        ),
    )
    op.create_index("ix_job_runs_schedule_id", "job_runs", ["schedule_id"])

    op.create_table(
        "triggers",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="user"),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("secret_hash", sa.String(128), nullable=False),
        sa.Column("filter", _JSONB, nullable=False),
        sa.Column("prompt_template", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_fired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_triggers_owner_enabled", "triggers", ["owner_type", "owner_id", "enabled"]
    )
    op.create_index("ix_triggers_secret_hash", "triggers", ["secret_hash"])


def downgrade() -> None:
    """Drop triggers, job_runs, and schedules tables."""
    op.drop_index("ix_triggers_secret_hash", table_name="triggers")
    op.drop_index("ix_triggers_owner_enabled", table_name="triggers")
    op.drop_table("triggers")

    op.drop_index("ix_job_runs_schedule_id", table_name="job_runs")
    op.drop_table("job_runs")

    op.drop_index("ix_schedules_owner", table_name="schedules")
    op.drop_index("ix_schedules_due", table_name="schedules")
    op.drop_table("schedules")
