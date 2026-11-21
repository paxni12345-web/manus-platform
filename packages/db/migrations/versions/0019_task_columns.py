"""Add nullable extension columns to tasks and users tables.

Revision ID: 0019
Revises: 0018
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

_ULID = sa.String(26)


def upgrade() -> None:
    """Add nullable extension columns and indexes on tasks and users."""
    op.add_column("tasks", sa.Column("org_id", _ULID, nullable=True))
    op.add_column("tasks", sa.Column("template_id", _ULID, nullable=True))
    op.add_column("tasks", sa.Column("schedule_id", _ULID, nullable=True))
    op.add_column("tasks", sa.Column("trigger_id", _ULID, nullable=True))
    op.add_column("tasks", sa.Column("parent_task_id", _ULID, nullable=True))
    op.create_index("ix_tasks_org_id", "tasks", ["org_id"])
    op.create_index("ix_tasks_schedule_id", "tasks", ["schedule_id"])
    op.create_index("ix_tasks_parent_task_id", "tasks", ["parent_task_id"])

    op.add_column("users", sa.Column("default_org_id", _ULID, nullable=True))
    op.add_column("users", sa.Column("consent_analytics", sa.Boolean(), nullable=True))
    op.add_column("users", sa.Column("consent_trajectory", sa.Boolean(), nullable=True))


def downgrade() -> None:
    """Remove extension columns and indexes from users and tasks without data loss."""
    op.drop_column("users", "consent_trajectory")
    op.drop_column("users", "consent_analytics")
    op.drop_column("users", "default_org_id")

    op.drop_index("ix_tasks_parent_task_id", table_name="tasks")
    op.drop_index("ix_tasks_schedule_id", table_name="tasks")
    op.drop_index("ix_tasks_org_id", table_name="tasks")
    op.drop_column("tasks", "parent_task_id")
    op.drop_column("tasks", "trigger_id")
    op.drop_column("tasks", "schedule_id")
    op.drop_column("tasks", "template_id")
    op.drop_column("tasks", "org_id")
