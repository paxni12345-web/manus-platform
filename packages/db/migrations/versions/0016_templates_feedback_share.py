"""Create task_templates, feedback, and share_links tables.

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create task_templates, feedback, and share_links tables."""
    op.create_table(
        "task_templates",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="system"),
        sa.Column("owner_id", _ULID, nullable=True),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("variables", _JSONB, nullable=False),
        sa.Column("category", sa.String(64), nullable=False, server_default="general"),
        sa.Column(
            "visibility", sa.String(16), nullable=False, server_default="private"
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_task_templates_slug", "task_templates", ["slug"], unique=True)
    op.create_index(
        "ix_task_templates_visibility",
        "task_templates",
        ["visibility", "category"],
    )

    op.create_table(
        "feedback",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_seq", sa.Integer(), nullable=True),
        sa.Column("rating", sa.String(16), nullable=False),
        sa.Column("tags", _JSONB, nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("task_id", "user_id", name="uq_feedback_task_user"),
    )
    op.create_index("ix_feedback_task_id", "feedback", ["task_id"])

    op.create_table(
        "share_links",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_share_links_task_id", "share_links", ["task_id"])


def downgrade() -> None:
    """Drop share_links, feedback, and task_templates tables."""
    op.drop_index("ix_share_links_task_id", table_name="share_links")
    op.drop_table("share_links")

    op.drop_index("ix_feedback_task_id", table_name="feedback")
    op.drop_table("feedback")

    op.drop_index("ix_task_templates_visibility", table_name="task_templates")
    op.drop_index("ix_task_templates_slug", table_name="task_templates")
    op.drop_table("task_templates")
