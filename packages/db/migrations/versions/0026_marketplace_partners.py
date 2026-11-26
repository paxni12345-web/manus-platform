"""Create marketplace, partner, white-label, and enterprise quote tables.

Revision ID: 0026
Revises: 0025
Create Date: 2026-11-26
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

_TS_NOW = sa.text("CURRENT_TIMESTAMP")
_MONEY = sa.Numeric(12, 6)
_TABLES = (
    "listings",
    "listing_versions",
    "submissions",
    "listing_reviews",
    "creator_balances",
    "payouts",
    "partners",
    "partner_orgs",
    "white_label_themes",
    "quotes",
    "contracts",
)


def _ts_cols(*, with_updated: bool = True) -> list[sa.Column[Any]]:
    cols = [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        )
    ]
    if with_updated:
        cols.append(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=_TS_NOW,
                nullable=False,
            )
        )
    return cols


def upgrade() -> None:
    """Create marketplace, partner, and quote/contract tables."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "listings",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("owner", sa.String(128), nullable=False),
        sa.Column("slug", sa.String(128), nullable=False),
        sa.Column("title", sa.String(160), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("visibility", sa.String(32), nullable=False, server_default="public"),
        sa.Column(
            "pricing_model", sa.String(32), nullable=False, server_default="free"
        ),
        sa.Column("price_amount", _MONEY, nullable=False, server_default="0"),
        sa.Column("currency", sa.String(8), nullable=False, server_default="usd"),
        sa.Column(
            "latest_version", sa.String(32), nullable=False, server_default="0.1.0"
        ),
        sa.Column("install_count", sa.Integer(), nullable=False, server_default="0"),
        *_ts_cols(),
        sa.PrimaryKeyConstraint("id", name="pk_listings"),
        sa.UniqueConstraint("slug", name="uq_listings_slug"),
    )
    op.create_index("ix_listings_owner", "listings", ["owner"])

    op.create_table(
        "listing_versions",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("listing_id", sa.String(26), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("bundle_key", sa.String(512), nullable=False),
        sa.Column("sha256", sa.String(128), nullable=False),
        sa.Column("manifest", json_type, nullable=False),
        sa.Column(
            "status", sa.String(32), nullable=False, server_default="pending_scan"
        ),
        *_ts_cols(with_updated=False),
        sa.ForeignKeyConstraint(["listing_id"], ["listings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_listing_versions"),
        sa.UniqueConstraint(
            "listing_id", "version", name="uq_listing_versions_listing_ver"
        ),
    )

    op.create_table(
        "submissions",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("listing_version_id", sa.String(26), nullable=False),
        sa.Column("submitter_id", sa.String(128), nullable=False),
        sa.Column("scan_result", json_type, nullable=False),
        sa.Column("reviewer", sa.String(128), nullable=True),
        sa.Column(
            "decision", sa.String(32), nullable=False, server_default="pending_scan"
        ),
        sa.Column("reason", sa.String(512), nullable=True),
        *_ts_cols(),
        sa.ForeignKeyConstraint(
            ["listing_version_id"], ["listing_versions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_submissions"),
    )

    op.create_table(
        "listing_reviews",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("listing_id", sa.String(26), nullable=False),
        sa.Column("user_id", sa.String(128), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("body", sa.String(2000), nullable=False, server_default=""),
        *_ts_cols(with_updated=False),
        sa.ForeignKeyConstraint(["listing_id"], ["listings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_listing_reviews"),
        sa.UniqueConstraint(
            "listing_id", "user_id", name="uq_listing_reviews_listing_user"
        ),
    )

    op.create_table(
        "creator_balances",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("owner", sa.String(128), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="usd"),
        sa.Column("available", _MONEY, nullable=False, server_default="0"),
        sa.Column("pending", _MONEY, nullable=False, server_default="0"),
        *_ts_cols(),
        sa.PrimaryKeyConstraint("id", name="pk_creator_balances"),
        sa.UniqueConstraint(
            "owner", "currency", name="uq_creator_balances_owner_currency"
        ),
    )

    op.create_table(
        "payouts",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("owner", sa.String(128), nullable=False),
        sa.Column("amount", _MONEY, nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="usd"),
        sa.Column("state", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("provider_ref", sa.String(128), nullable=False, server_default=""),
        sa.Column(
            "kyc_verified", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("approvers", json_type, nullable=False),
        *_ts_cols(),
        sa.PrimaryKeyConstraint("id", name="pk_payouts"),
    )

    op.create_table(
        "partners",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("state", sa.String(32), nullable=False, server_default="onboarding"),
        sa.Column("tier", sa.String(32), nullable=False, server_default="silver"),
        sa.Column("commission_rate", _MONEY, nullable=False, server_default="0.15"),
        sa.Column("terms_ref", sa.String(128), nullable=False, server_default=""),
        *_ts_cols(),
        sa.PrimaryKeyConstraint("id", name="pk_partners"),
    )

    op.create_table(
        "partner_orgs",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("partner_id", sa.String(26), nullable=False),
        sa.Column("org_id", sa.String(26), nullable=False),
        *_ts_cols(with_updated=False),
        sa.ForeignKeyConstraint(["partner_id"], ["partners.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_partner_orgs"),
        sa.UniqueConstraint("partner_id", "org_id", name="uq_partner_orgs_partner_org"),
    )

    op.create_table(
        "white_label_themes",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("partner_id", sa.String(26), nullable=False),
        sa.Column("theme", json_type, nullable=False),
        sa.Column("domain", sa.String(255), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        *_ts_cols(),
        sa.ForeignKeyConstraint(["partner_id"], ["partners.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_white_label_themes"),
        sa.UniqueConstraint("partner_id", name="uq_white_label_themes_partner_id"),
    )

    op.create_table(
        "quotes",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("org_id", sa.String(26), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="usd"),
        sa.Column("items", json_type, nullable=False),
        sa.Column("total", _MONEY, nullable=False, server_default="0"),
        sa.Column("state", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        *_ts_cols(),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_quotes"),
    )

    op.create_table(
        "contracts",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("quote_id", sa.String(26), nullable=False),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("terms_ref", sa.String(255), nullable=False),
        *_ts_cols(with_updated=False),
        sa.ForeignKeyConstraint(["quote_id"], ["quotes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_contracts"),
        sa.UniqueConstraint("quote_id", name="uq_contracts_quote_id"),
    )


def downgrade() -> None:
    """Drop marketplace, partner, and quote/contract tables."""
    for table in reversed(_TABLES):
        op.drop_table(table)
