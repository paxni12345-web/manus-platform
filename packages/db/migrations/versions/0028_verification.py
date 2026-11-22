"""Create verification_runs table, index, and PostgreSQL RLS policy.

Revision ID: 0028
Revises: 0020
Create Date: 2026-11-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0028"
down_revision = "0020"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_CUR_ORG = "current_setting('app.current_org_id', true)"
_TASK_SCOPED = (
    _BYPASS  # noqa: S608
    + " OR EXISTS (SELECT 1 FROM tasks t WHERE t.id = task_id AND (t.user_id = "
    + _CUR_USER
    + " OR (t.org_id IS NOT NULL AND t.org_id = "
    + _CUR_ORG
    + ")))"
)


def upgrade() -> None:
    """Create verification_runs table, task/created_at index, and PG RLS policy."""
    op.create_table(
        "verification_runs",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "task_id",
            _ULID,
            sa.ForeignKey("tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("criteria", _JSONB, nullable=False),
        sa.Column("verdict", _JSONB, nullable=False),
        sa.Column("rounds", _JSONB, nullable=False),
        sa.Column(
            "total_cost_usd",
            sa.Numeric(12, 6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_verification_runs_task_id_created_at",
        "verification_runs",
        ["task_id", "created_at"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE verification_runs ENABLE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_verification_runs "
            f"ON verification_runs USING ({_TASK_SCOPED})"
        )


def downgrade() -> None:
    """Drop PG RLS policy, index, and verification_runs table."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_verification_runs "
            "ON verification_runs"
        )
        op.execute("ALTER TABLE verification_runs DISABLE ROW LEVEL SECURITY")

    op.drop_index(
        "ix_verification_runs_task_id_created_at",
        table_name="verification_runs",
    )
    op.drop_table("verification_runs")
