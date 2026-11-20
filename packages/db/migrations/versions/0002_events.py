"""Create append-only events table with unique per-task sequence ordering.

Revision ID: 0002_events
Revises: 0001_core_tables
Create Date: 2026-11-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_events"
down_revision = "0001_core_tables"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create events table with UniqueConstraint(task_id, seq) and index."""
    op.create_table(
        "events",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(64), nullable=False),
        sa.Column("payload", _JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("task_id", "seq", name="uq_events_task_id_seq"),
        sa.CheckConstraint("seq >= 1", name="ck_events_seq_positive"),
    )
    op.create_index("ix_events_task_id_seq", "events", ["task_id", "seq"])


def downgrade() -> None:
    """Drop events table and sequence index."""
    op.drop_index("ix_events_task_id_seq", table_name="events")
    op.drop_table("events")
