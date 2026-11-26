"""Create gui_sessions and gui_steps tables with task index.

Revision ID: 0021
Revises: 0027
Create Date: 2026-11-26
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0027"
branch_labels = None
depends_on = None

_TS_NOW = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    """Create gui_sessions and gui_steps tables and task/step indexes."""
    op.create_table(
        "gui_sessions",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("task_id", sa.String(26), nullable=False),
        sa.Column("user_id", sa.String(128), nullable=False, server_default=""),
        sa.Column(
            "env_kind",
            sa.String(32),
            nullable=False,
            server_default="linux_desktop",
        ),
        sa.Column(
            "state",
            sa.String(32),
            nullable=False,
            server_default="starting",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recording_key", sa.String(512), nullable=True),
        sa.Column("takeover_reason", sa.String(32), nullable=True),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_gui_sessions"),
    )
    op.create_index("ix_gui_sessions_task_id", "gui_sessions", ["task_id"])
    op.create_index("ix_gui_sessions_user_id", "gui_sessions", ["user_id"])

    op.create_table(
        "gui_steps",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("session_id", sa.String(26), nullable=False),
        sa.Column("step_index", sa.Integer(), nullable=False),
        sa.Column("action", sa.JSON(), nullable=False),
        sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("masked_screenshot_key", sa.String(512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["gui_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_gui_steps"),
    )
    op.create_index(
        "ix_gui_steps_session_step",
        "gui_steps",
        ["session_id", "step_index"],
        unique=True,
    )


def downgrade() -> None:
    """Drop gui_steps and gui_sessions tables."""
    op.drop_index("ix_gui_steps_session_step", table_name="gui_steps")
    op.drop_table("gui_steps")
    op.drop_index("ix_gui_sessions_user_id", table_name="gui_sessions")
    op.drop_index("ix_gui_sessions_task_id", table_name="gui_sessions")
    op.drop_table("gui_sessions")
