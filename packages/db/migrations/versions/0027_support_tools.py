"""Create support_cases and impersonation_sessions tables with PG RLS policies.

Revision ID: 0027
Revises: 0026
Create Date: 2026-11-26
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

_TS_NOW = sa.text("CURRENT_TIMESTAMP")
_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_ORG = "current_setting('app.current_org_id', true)"
_ORG_ISOLATION = f"{_BYPASS} OR org_id = {_CUR_ORG}"
_IMPERSONATION_ISOLATION = (
    f"{_BYPASS} OR EXISTS ("  # noqa: S608
    "SELECT 1 FROM support_cases sc "
    f"WHERE sc.id = case_id AND sc.org_id = {_CUR_ORG}"
    ")"
)
_TABLES = ("support_cases", "impersonation_sessions")


def upgrade() -> None:
    """Create support_cases and impersonation_sessions tables with PG RLS."""
    op.create_table(
        "support_cases",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("org_id", sa.String(26), nullable=False),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("subject", sa.String(240), nullable=False, server_default=""),
        sa.Column("severity", sa.String(32), nullable=False, server_default="medium"),
        sa.Column("state", sa.String(32), nullable=False, server_default="open"),
        sa.Column("assignee", sa.String(128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_support_cases"),
    )
    op.create_index("ix_support_cases_org_id", "support_cases", ["org_id"])

    op.create_table(
        "impersonation_sessions",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("case_id", sa.String(26), nullable=False),
        sa.Column("admin_id", sa.String(128), nullable=False),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("reason", sa.String(512), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["support_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_impersonation_sessions"),
    )
    op.create_index(
        "ix_impersonation_sessions_case_id", "impersonation_sessions", ["case_id"]
    )

    if op.get_bind().dialect.name == "postgresql":
        policies = {
            "support_cases": _ORG_ISOLATION,
            "impersonation_sessions": _IMPERSONATION_ISOLATION,
        }
        for table, expr in policies.items():
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                f"USING ({expr}) WITH CHECK ({expr})"
            )


def downgrade() -> None:
    """Drop PG RLS policies and support/impersonation tables."""
    if op.get_bind().dialect.name == "postgresql":
        for table in reversed(_TABLES):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    for table in reversed(_TABLES):
        op.drop_table(table)
