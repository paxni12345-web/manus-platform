"""Create enterprise governance tables and PostgreSQL RLS policies.

Revision ID: 0025
Revises: 0014
Create Date: 2026-11-26
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0025"
down_revision = "0014"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_ORG = "current_setting('app.current_org_id', true)"
_ORG_DIRECT = f"{_BYPASS} OR org_id = {_CUR_ORG}"
_TS_NOW = sa.text("CURRENT_TIMESTAMP")

_ORG_TABLES = (
    "dlp_policies",
    "dlp_findings",
    "legal_holds",
    "hold_custodians",
    "compliance_evidence",
    "org_key_configs",
    "siem_configs",
    "org_session_policies",
    "org_ip_allowlists",
    "approval_requests_multi",
)


def _create_org_table(
    name: str,
    *cols: sa.Column[Any],
    unique_org: bool = False,
    with_updated: bool = True,
    extra_fks: tuple[sa.ForeignKeyConstraint, ...] = (),
) -> None:
    constraints: list[sa.Constraint] = [
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=f"pk_{name}"),
        *extra_fks,
    ]
    if unique_org:
        constraints.append(sa.UniqueConstraint("org_id", name=f"uq_{name}_org_id"))
    ts_cols = [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        )
    ]
    if with_updated:
        ts_cols.append(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=_TS_NOW,
                nullable=False,
            )
        )
    op.create_table(
        name,
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("org_id", sa.String(length=26), nullable=False),
        *cols,
        *ts_cols,
        *constraints,
    )
    op.create_index(f"ix_{name}_org_id", name, ["org_id"])


def upgrade() -> None:
    """Create enterprise governance tables, indexes, and PG RLS policies."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    _create_org_table(
        "dlp_policies",
        sa.Column("policy", json_type, nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("updated_by", sa.String(length=128), nullable=False),
        unique_org=True,
    )
    _create_org_table(
        "dlp_findings",
        sa.Column("scan_point", sa.String(length=32), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("ref_hash", sa.String(length=128), nullable=False),
        with_updated=False,
    )
    op.create_index(
        "ix_dlp_findings_org_created", "dlp_findings", ["org_id", "created_at"]
    )

    _create_org_table(
        "legal_holds",
        sa.Column("scope", json_type, nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="active"
        ),
        sa.Column("created_by", sa.String(length=128), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        with_updated=False,
    )
    _create_org_table(
        "hold_custodians",
        sa.Column("hold_id", sa.String(length=26), nullable=False),
        sa.Column("custodian_id", sa.String(length=128), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("note", sa.String(length=512), nullable=False, server_default=""),
        with_updated=False,
        extra_fks=(
            sa.ForeignKeyConstraint(
                ["hold_id"], ["legal_holds.id"], ondelete="CASCADE"
            ),
        ),
    )
    op.create_index("ix_hold_custodians_hold_id", "hold_custodians", ["hold_id"])

    _create_org_table(
        "compliance_evidence",
        sa.Column("control_id", sa.String(length=64), nullable=False),
        sa.Column("result", sa.String(length=16), nullable=False),
        sa.Column("evidence_key", sa.String(length=512), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hash", sa.String(length=64), nullable=False),
        with_updated=False,
    )
    op.create_index(
        "ix_compliance_evidence_org_control",
        "compliance_evidence",
        ["org_id", "control_id"],
    )

    _create_org_table(
        "org_key_configs",
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("key_ref", sa.String(length=512), nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="active"
        ),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        unique_org=True,
    )
    _create_org_table(
        "siem_configs",
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("endpoint", sa.String(length=512), nullable=False),
        sa.Column("secret_ref", sa.String(length=255), nullable=False),
        sa.Column("filters", json_type, nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    _create_org_table(
        "org_session_policies",
        sa.Column("policy", json_type, nullable=False),
        unique_org=True,
    )
    _create_org_table(
        "org_ip_allowlists",
        sa.Column("cidrs", json_type, nullable=False),
        sa.Column(
            "trust_proxy_headers",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "recovery_bypass_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        unique_org=True,
    )
    _create_org_table(
        "approval_requests_multi",
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("requested_by", sa.String(length=128), nullable=False),
        sa.Column("required", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("approvals", json_type, nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="pending"
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )

    if op.get_bind().dialect.name == "postgresql":
        for table in _ORG_TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                f"USING ({_ORG_DIRECT}) WITH CHECK ({_ORG_DIRECT})"
            )


def downgrade() -> None:
    """Drop PG RLS policies, indexes, and enterprise governance tables."""
    if op.get_bind().dialect.name == "postgresql":
        for table in reversed(_ORG_TABLES):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    for table in reversed(_ORG_TABLES):
        op.drop_table(table)
