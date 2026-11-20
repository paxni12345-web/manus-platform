"""Create versioned files table and agent checkpoints table.

Revision ID: 0003_files_checkpoints
Revises: 0002_events
Create Date: 2026-11-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_files_checkpoints"
down_revision = "0002_events"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create files and checkpoints tables."""
    op.create_table(
        "files",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("path", sa.String(1024), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("mime", sa.String(255), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("storage_key", sa.String(1024), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column(
            "is_deliverable",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "task_id", "path", "version", name="uq_files_task_id_path_version"
        ),
        sa.CheckConstraint("version >= 1", name="ck_files_version_positive"),
        sa.CheckConstraint("size >= 0", name="ck_files_size_non_negative"),
    )
    op.create_index(
        "ix_files_task_id_deliverable", "files", ["task_id", "is_deliverable"]
    )

    op.create_table(
        "checkpoints",
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("step_seq", sa.Integer(), primary_key=True),
        sa.Column("state_version", sa.Integer(), nullable=False),
        sa.Column("state", _JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "step_seq >= 0", name="ck_checkpoints_step_seq_non_negative"
        ),
        sa.CheckConstraint(
            "state_version >= 1", name="ck_checkpoints_state_version_positive"
        ),
    )


def downgrade() -> None:
    """Drop checkpoints and files tables."""
    op.drop_table("checkpoints")
    op.drop_index("ix_files_task_id_deliverable", table_name="files")
    op.drop_table("files")
