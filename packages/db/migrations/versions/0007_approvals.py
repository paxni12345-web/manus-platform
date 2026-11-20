"""Create human-in-the-loop approvals table for high-risk tool gates.

Revision ID: 0007_approvals
Revises: 0006_api_keys_audit
Create Date: 2026-11-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_approvals"
down_revision = "0006_api_keys_audit"
branch_labels = None
depends_on = None

_ULID = sa.String(26)


def upgrade() -> None:
    """Create approvals table with task, step, and status indexes."""
    op.create_table(
        "approvals",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "step_id",
            _ULID,
            sa.ForeignKey("steps.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(512), nullable=False),
        sa.Column("risk", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "resolved_by",
            _ULID,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_approvals_task_id", "approvals", ["task_id"])
    op.create_index("ix_approvals_step_id", "approvals", ["step_id"])
    op.create_index("ix_approvals_status", "approvals", ["status"])
    op.create_index("ix_approvals_task_status", "approvals", ["task_id", "status"])


def downgrade() -> None:
    """Drop approvals indexes and table."""
    op.drop_index("ix_approvals_task_status", table_name="approvals")
    op.drop_index("ix_approvals_status", table_name="approvals")
    op.drop_index("ix_approvals_step_id", table_name="approvals")
    op.drop_index("ix_approvals_task_id", table_name="approvals")
    op.drop_table("approvals")
