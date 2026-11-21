"""Create notifications, notification_prefs, webhook_endpoints, and webhook_deliveries.

Revision ID: 0015
Revises: 0013
Create Date: 2026-11-21
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0015"
down_revision = "0013"
branch_labels = None
depends_on = None

_JSONB = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
_ULID = sa.String(26)


def upgrade() -> None:
    """Create notification and outbound webhook tables."""
    op.create_table(
        "notifications",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(24), nullable=False),
        sa.Column("template", sa.String(128), nullable=False),
        sa.Column("payload", _JSONB, nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("dedupe_key", sa.String(128), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "user_id", "channel", "dedupe_key", name="uq_notifications_dedupe"
        ),
    )
    op.create_index(
        "ix_notifications_user_read_at",
        "notifications",
        ["user_id", "read_at"],
    )

    op.create_table(
        "notification_prefs",
        sa.Column(
            "user_id",
            _ULID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("matrix", _JSONB, nullable=False),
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
        "webhook_endpoints",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="user"),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("url", sa.String(512), nullable=False),
        sa.Column("secret_hash", sa.String(128), nullable=False),
        sa.Column("events", _JSONB, nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_webhook_endpoints_owner",
        "webhook_endpoints",
        ["owner_type", "owner_id", "active"],
    )

    op.create_table(
        "webhook_deliveries",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "endpoint_id",
            _ULID,
            sa.ForeignKey("webhook_endpoints.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_id", _ULID, nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("response_code", sa.Integer(), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_webhook_deliveries_status_retry",
        "webhook_deliveries",
        ["status", "next_retry_at"],
    )
    op.create_index(
        "ix_webhook_deliveries_endpoint_id",
        "webhook_deliveries",
        ["endpoint_id"],
    )


def downgrade() -> None:
    """Drop webhook_deliveries, webhook_endpoints, notification_prefs, notifications."""
    op.drop_index("ix_webhook_deliveries_endpoint_id", table_name="webhook_deliveries")
    op.drop_index("ix_webhook_deliveries_status_retry", table_name="webhook_deliveries")
    op.drop_table("webhook_deliveries")

    op.drop_index("ix_webhook_endpoints_owner", table_name="webhook_endpoints")
    op.drop_table("webhook_endpoints")

    op.drop_table("notification_prefs")

    op.drop_index("ix_notifications_user_read_at", table_name="notifications")
    op.drop_table("notifications")
