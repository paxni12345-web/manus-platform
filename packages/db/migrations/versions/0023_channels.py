"""Create channel_configs, external_identities, and channel_message_log tables.

Revision ID: 0023
Revises: 0033
Create Date: 2026-11-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0023"
down_revision = "0033"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_OWNER_DIRECT = f"{_BYPASS} OR owner = {_CUR_USER}"
_USER_DIRECT = f"{_BYPASS} OR user_id = {_CUR_USER}"


def upgrade() -> None:
    """Create channel tables, indexes, and PostgreSQL RLS policies."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "channel_configs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("owner", sa.String(length=26), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("credentials_ref", sa.String(length=128), nullable=False),
        sa.Column("settings", json_type, nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="pk_channel_configs"),
        sa.UniqueConstraint(
            "owner", "channel", name="uq_channel_configs_owner_channel"
        ),
    )
    op.create_index("ix_channel_configs_owner", "channel_configs", ["owner"])

    op.create_table(
        "external_identities",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("external_id_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=26), nullable=False),
        sa.Column(
            "linked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_external_identities"),
        sa.UniqueConstraint(
            "channel",
            "external_id_hash",
            name="uq_external_identities_channel_hash",
        ),
    )
    op.create_index(
        "ix_external_identities_external_id_hash",
        "external_identities",
        ["external_id_hash"],
    )
    op.create_index(
        "ix_external_identities_user_id",
        "external_identities",
        ["user_id"],
    )

    op.create_table(
        "channel_message_log",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_channel_message_log"),
    )
    op.create_index(
        "ix_channel_message_log_event_id",
        "channel_message_log",
        ["event_id"],
    )
    op.create_index(
        "ix_channel_message_log_channel_created",
        "channel_message_log",
        ["channel", "created_at"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE channel_configs ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE channel_configs FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_channel_configs ON channel_configs "
            f"USING ({_OWNER_DIRECT}) WITH CHECK ({_OWNER_DIRECT})"
        )
        op.execute("ALTER TABLE external_identities ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE external_identities FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_external_identities ON external_identities "
            f"USING ({_USER_DIRECT}) WITH CHECK ({_USER_DIRECT})"
        )


def downgrade() -> None:
    """Drop PostgreSQL RLS policies, indexes, and channel tables."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_external_identities "
            "ON external_identities"
        )
        op.execute("ALTER TABLE external_identities DISABLE ROW LEVEL SECURITY")
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_channel_configs ON channel_configs"
        )
        op.execute("ALTER TABLE channel_configs DISABLE ROW LEVEL SECURITY")

    op.drop_index(
        "ix_channel_message_log_channel_created", table_name="channel_message_log"
    )
    op.drop_index("ix_channel_message_log_event_id", table_name="channel_message_log")
    op.drop_table("channel_message_log")

    op.drop_index("ix_external_identities_user_id", table_name="external_identities")
    op.drop_index(
        "ix_external_identities_external_id_hash", table_name="external_identities"
    )
    op.drop_table("external_identities")

    op.drop_index("ix_channel_configs_owner", table_name="channel_configs")
    op.drop_table("channel_configs")
