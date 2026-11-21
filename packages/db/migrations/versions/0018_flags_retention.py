"""Create feature_flags and retention_jobs tables.

Revision ID: 0018
Revises: 0017
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create feature_flags and retention_jobs tables."""
    op.create_table(
        "feature_flags",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("rules", _JSONB, nullable=False),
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
    )

    op.create_table(
        "retention_jobs",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="user"),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("artifact_key", sa.String(1024), nullable=True),
    )
    op.create_index(
        "ix_retention_jobs_owner_status",
        "retention_jobs",
        ["owner_type", "owner_id", "status"],
    )


def downgrade() -> None:
    """Drop retention_jobs and feature_flags tables."""
    op.drop_index("ix_retention_jobs_owner_status", table_name="retention_jobs")
    op.drop_table("retention_jobs")
    op.drop_table("feature_flags")
