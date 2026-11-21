"""Create browser_profiles and takeover_sessions tables.

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

_ULID = sa.String(26)


def upgrade() -> None:
    """Create browser_profiles and takeover_sessions tables."""
    op.create_table(
        "browser_profiles",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("storage_key", sa.String(1024), nullable=False),
        sa.Column("key_id", sa.String(64), nullable=False),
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
        sa.UniqueConstraint("user_id", "name", name="uq_browser_profiles_user_name"),
    )
    op.create_index("ix_browser_profiles_user_id", "browser_profiles", ["user_id"])

    op.create_table(
        "takeover_sessions",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reason", sa.String(32), nullable=False),
        sa.Column("state", sa.String(32), nullable=False, server_default="requested"),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "by_user",
            _ULID,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_takeover_sessions_task_state",
        "takeover_sessions",
        ["task_id", "state"],
    )


def downgrade() -> None:
    """Drop takeover_sessions and browser_profiles tables."""
    op.drop_index("ix_takeover_sessions_task_state", table_name="takeover_sessions")
    op.drop_table("takeover_sessions")
    op.drop_index("ix_browser_profiles_user_id", table_name="browser_profiles")
    op.drop_table("browser_profiles")
