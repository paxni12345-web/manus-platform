"""Create org_policy_docs and canary_events tables with PostgreSQL RLS.

Revision ID: 0032
Revises: 0028
Create Date: 2026-11-22
"""

from __future__ import annotations

from typing import Final

import sqlalchemy as sa
from alembic import op

revision = "0032"
down_revision = "0028"
branch_labels = None
depends_on = None

_ULID = sa.String(26)
_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_ORG = "current_setting('app.current_org_id', true)"
_ORG_DIRECT = _BYPASS + " OR org_id = " + _CUR_ORG

_RLS_TABLES: Final[tuple[str, ...]] = ("org_policy_docs", "canary_events")


def upgrade() -> None:
    """Create org_policy_docs and canary_events tables and apply PG RLS."""
    op.create_table(
        "org_policy_docs",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "org_id",
            _ULID,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("compiled_ref", sa.String(512), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column(
            "created_by",
            _ULID,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("org_id", "version", name="uq_org_policy_docs_org_version"),
        sa.CheckConstraint("version >= 1", name="ck_org_policy_docs_version_positive"),
    )
    op.create_index("ix_org_policy_docs_org_id", "org_policy_docs", ["org_id"])

    op.create_table(
        "canary_events",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "org_id",
            _ULID,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("ref_hash", sa.String(128), nullable=False),
        sa.Column("sink", sa.String(128), nullable=False, server_default=""),
        sa.Column(
            "at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_canary_events_org_id", "canary_events", ["org_id"])
    op.create_index("ix_canary_events_ref_hash", "canary_events", ["ref_hash"])

    if op.get_bind().dialect.name == "postgresql":
        for table in _RLS_TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                f"USING ({_ORG_DIRECT})"
            )


def downgrade() -> None:
    """Drop PG RLS policies and remove canary_events and org_policy_docs."""
    if op.get_bind().dialect.name == "postgresql":
        for table in reversed(_RLS_TABLES):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_canary_events_ref_hash", table_name="canary_events")
    op.drop_index("ix_canary_events_org_id", table_name="canary_events")
    op.drop_table("canary_events")

    op.drop_index("ix_org_policy_docs_org_id", table_name="org_policy_docs")
    op.drop_table("org_policy_docs")
