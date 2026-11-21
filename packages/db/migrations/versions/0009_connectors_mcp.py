"""Create connector_accounts, connector_tokens, and mcp_servers tables.

Revision ID: 0009
Revises: 0008_rls_policies
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008_rls_policies"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create connector_accounts, connector_tokens, and mcp_servers tables."""
    op.create_table(
        "connector_accounts",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("connector_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("scopes", _JSONB, nullable=False),
        sa.Column("token_ref", sa.String(255), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_connector_accounts_owner_connector",
        "connector_accounts",
        ["owner_type", "owner_id", "connector_id"],
    )

    op.create_table(
        "connector_tokens",
        sa.Column(
            "account_id",
            _ULID,
            sa.ForeignKey("connector_accounts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("key_id", sa.String(64), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        sa.Column(
            "rotated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "mcp_servers",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="user"),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("transport", sa.String(16), nullable=False),
        sa.Column("config", _JSONB, nullable=False),
        sa.Column("allowed_tools", _JSONB, nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_mcp_servers_owner",
        "mcp_servers",
        ["owner_type", "owner_id", "enabled"],
    )


def downgrade() -> None:
    """Drop mcp_servers, connector_tokens, and connector_accounts."""
    op.drop_index("ix_mcp_servers_owner", table_name="mcp_servers")
    op.drop_table("mcp_servers")
    op.drop_table("connector_tokens")
    op.drop_index(
        "ix_connector_accounts_owner_connector", table_name="connector_accounts"
    )
    op.drop_table("connector_accounts")
