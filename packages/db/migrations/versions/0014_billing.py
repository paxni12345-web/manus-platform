"""Create sso_connections, scim_tokens, credit_ledger, invoices, stripe_events + view.

Revision ID: 0014
Revises: 0022
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014"
down_revision = "0022"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_CUR_ORG = "current_setting('app.current_org_id', true)"
_OWNER_DIRECT = f"{_BYPASS} OR owner = {_CUR_USER}"
_ORG_DIRECT = f"{_BYPASS} OR org_id = {_CUR_ORG}"

_CREDIT_BALANCES_VIEW = (
    "CREATE VIEW credit_balances AS "
    "SELECT owner, "
    "COALESCE(SUM(CASE WHEN kind IN ('grant', 'refund', 'release') "
    "THEN amount ELSE -amount END), 0) AS available, "
    "COALESCE(SUM(CASE WHEN kind = 'hold' THEN amount "
    "WHEN kind = 'release' THEN -amount ELSE 0 END), 0) AS held "
    "FROM credit_ledger GROUP BY owner"
)


def upgrade() -> None:
    """Create SSO/SCIM and billing tables, credit_balances view, and PG RLS."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    money_type = sa.Numeric(precision=12, scale=6)

    op.create_table(
        "sso_connections",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("org_id", sa.String(length=26), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("config", json_type, nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_sso_connections"),
    )
    op.create_index("ix_sso_connections_org_id", "sso_connections", ["org_id"])
    op.create_index("ix_sso_connections_domain", "sso_connections", ["domain"])

    op.create_table(
        "scim_tokens",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("org_id", sa.String(length=26), nullable=False),
        sa.Column("hash", sa.String(length=128), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_scim_tokens"),
        sa.UniqueConstraint("hash", name="uq_scim_tokens_hash"),
    )
    op.create_index("ix_scim_tokens_org_id", "scim_tokens", ["org_id"])
    op.create_index("ix_scim_tokens_hash", "scim_tokens", ["hash"])

    op.create_table(
        "credit_ledger",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("owner", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("amount", money_type, nullable=False),
        sa.Column("task_id", sa.String(length=128), nullable=True),
        sa.Column("ref", sa.String(length=256), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("amount > 0", name="ck_credit_ledger_amount_pos"),
        sa.PrimaryKeyConstraint("id", name="pk_credit_ledger"),
    )
    op.create_index("ix_credit_ledger_owner", "credit_ledger", ["owner"])
    op.create_index("ix_credit_ledger_task_id", "credit_ledger", ["task_id"])
    op.create_index(
        "ix_credit_ledger_owner_created", "credit_ledger", ["owner", "created_at"]
    )
    op.create_index(
        "ix_credit_ledger_owner_kind_ref", "credit_ledger", ["owner", "kind", "ref"]
    )

    op.create_table(
        "invoices",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("owner", sa.String(length=128), nullable=False),
        sa.Column("stripe_id", sa.String(length=128), nullable=False),
        sa.Column("amount", money_type, nullable=False),
        sa.Column(
            "currency", sa.String(length=8), nullable=False, server_default="usd"
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("period", sa.String(length=64), nullable=False),
        sa.Column("pdf_key", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("amount >= 0", name="ck_invoices_amount_nonneg"),
        sa.PrimaryKeyConstraint("id", name="pk_invoices"),
        sa.UniqueConstraint("stripe_id", name="uq_invoices_stripe_id"),
    )
    op.create_index("ix_invoices_owner", "invoices", ["owner"])
    op.create_index("ix_invoices_stripe_id", "invoices", ["stripe_id"])
    op.create_index("ix_invoices_owner_period", "invoices", ["owner", "period"])

    op.create_table(
        "stripe_events",
        sa.Column("id", sa.String(length=128), nullable=False),
        sa.Column("type", sa.String(length=128), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_stripe_events"),
    )
    op.create_index("ix_stripe_events_type", "stripe_events", ["type"])

    op.execute(_CREDIT_BALANCES_VIEW)

    if op.get_bind().dialect.name == "postgresql":
        for table in ("sso_connections", "scim_tokens"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                f"USING ({_ORG_DIRECT}) WITH CHECK ({_ORG_DIRECT})"
            )
        for table in ("credit_ledger", "invoices"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                f"USING ({_OWNER_DIRECT}) WITH CHECK ({_OWNER_DIRECT})"
            )


def downgrade() -> None:
    """Drop PG RLS policies, credit_balances view, indexes, and E9 tables."""
    if op.get_bind().dialect.name == "postgresql":
        for table in ("invoices", "credit_ledger", "scim_tokens", "sso_connections"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.execute("DROP VIEW IF EXISTS credit_balances")

    op.drop_index("ix_stripe_events_type", table_name="stripe_events")
    op.drop_table("stripe_events")

    op.drop_index("ix_invoices_owner_period", table_name="invoices")
    op.drop_index("ix_invoices_stripe_id", table_name="invoices")
    op.drop_index("ix_invoices_owner", table_name="invoices")
    op.drop_table("invoices")

    op.drop_index("ix_credit_ledger_owner_kind_ref", table_name="credit_ledger")
    op.drop_index("ix_credit_ledger_owner_created", table_name="credit_ledger")
    op.drop_index("ix_credit_ledger_task_id", table_name="credit_ledger")
    op.drop_index("ix_credit_ledger_owner", table_name="credit_ledger")
    op.drop_table("credit_ledger")

    op.drop_index("ix_scim_tokens_hash", table_name="scim_tokens")
    op.drop_index("ix_scim_tokens_org_id", table_name="scim_tokens")
    op.drop_table("scim_tokens")

    op.drop_index("ix_sso_connections_domain", table_name="sso_connections")
    op.drop_index("ix_sso_connections_org_id", table_name="sso_connections")
    op.drop_table("sso_connections")
