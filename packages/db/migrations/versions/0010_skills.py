"""Create skills table with owner/name/version uniqueness constraint.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create skills table."""
    op.create_table(
        "skills",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("source", sa.String(24), nullable=False),
        sa.Column("manifest", _JSONB, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "owner_type",
            "owner_id",
            "name",
            "version",
            name="uq_skills_owner_name_version",
        ),
    )
    op.create_index(
        "ix_skills_owner_enabled",
        "skills",
        ["owner_type", "owner_id", "enabled"],
    )


def downgrade() -> None:
    """Drop skills table and indexes."""
    op.drop_index("ix_skills_owner_enabled", table_name="skills")
    op.drop_table("skills")
