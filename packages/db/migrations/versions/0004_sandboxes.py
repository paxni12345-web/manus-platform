"""Create isolated execution sandboxes lifecycle table.

Revision ID: 0004_sandboxes
Revises: 0003_files_checkpoints
Create Date: 2026-11-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_sandboxes"
down_revision = "0003_files_checkpoints"
branch_labels = None
depends_on = None

_ULID = sa.String(26)


def upgrade() -> None:
    """Create sandboxes table with TTL, provider, status, and task indexes."""
    op.create_table(
        "sandboxes",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("endpoint", sa.String(512), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("snapshot_key", sa.String(1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_sandboxes_task_id", "sandboxes", ["task_id"])
    op.create_index("ix_sandboxes_external_id", "sandboxes", ["external_id"])
    op.create_index("ix_sandboxes_status", "sandboxes", ["status"])
    op.create_index("ix_sandboxes_expires_at", "sandboxes", ["expires_at"])
    op.create_index("ix_sandboxes_status_provider", "sandboxes", ["status", "provider"])


def downgrade() -> None:
    """Drop sandboxes indexes and table."""
    op.drop_index("ix_sandboxes_status_provider", table_name="sandboxes")
    op.drop_index("ix_sandboxes_expires_at", table_name="sandboxes")
    op.drop_index("ix_sandboxes_status", table_name="sandboxes")
    op.drop_index("ix_sandboxes_external_id", table_name="sandboxes")
    op.drop_index("ix_sandboxes_task_id", table_name="sandboxes")
    op.drop_table("sandboxes")
