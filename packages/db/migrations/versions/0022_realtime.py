"""Create voice_sessions, transcripts, call_records, and render_jobs tables.

Revision ID: 0022
Revises: 0029
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0022"
down_revision = "0029"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_USER_DIRECT = f"{_BYPASS} OR user_id = {_CUR_USER}"


def upgrade() -> None:
    """Create realtime voice, transcript, telephony, and render tables + PG RLS."""
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "voice_sessions",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("user_id", sa.String(length=26), nullable=False),
        sa.Column(
            "channel", sa.String(length=64), nullable=False, server_default="web_webrtc"
        ),
        sa.Column("lang", sa.String(length=16), nullable=False, server_default="th"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_json", json_type, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_voice_sessions"),
    )
    op.create_index("ix_voice_sessions_task_id", "voice_sessions", ["task_id"])
    op.create_index("ix_voice_sessions_user_id", "voice_sessions", ["user_id"])

    op.create_table(
        "transcripts",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("session_id", sa.String(length=26), nullable=False),
        sa.Column(
            "speaker", sa.String(length=64), nullable=False, server_default="user"
        ),
        sa.Column(
            "ts",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["session_id"], ["voice_sessions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_transcripts"),
    )
    op.create_index("ix_transcripts_session_id", "transcripts", ["session_id"])
    op.create_index("ix_transcripts_ts", "transcripts", ["ts"])
    op.create_index(
        "ix_transcripts_retention_until", "transcripts", ["retention_until"]
    )

    op.create_table(
        "call_records",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("user_id", sa.String(length=26), nullable=True),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("from_ref", sa.String(length=128), nullable=False),
        sa.Column("to_ref", sa.String(length=128), nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="ringing"
        ),
        sa.Column("duration", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recording_key", sa.String(length=256), nullable=True),
        sa.Column(
            "campaign_approved",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_call_records"),
    )
    op.create_index("ix_call_records_user_id", "call_records", ["user_id"])

    op.create_table(
        "render_jobs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("user_id", sa.String(length=26), nullable=False),
        sa.Column("spec", json_type, nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="queued"
        ),
        sa.Column("output_key", sa.String(length=256), nullable=True),
        sa.Column(
            "cost",
            sa.Numeric(precision=12, scale=6),
            nullable=False,
            server_default="0.000000",
        ),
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
        sa.PrimaryKeyConstraint("id", name="pk_render_jobs"),
    )
    op.create_index("ix_render_jobs_task_id", "render_jobs", ["task_id"])
    op.create_index("ix_render_jobs_user_id", "render_jobs", ["user_id"])

    if op.get_bind().dialect.name == "postgresql":
        for table in ("voice_sessions", "render_jobs"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE POLICY tenant_isolation_{table} ON {table} "
                f"USING ({_USER_DIRECT}) WITH CHECK ({_USER_DIRECT})"
            )


def downgrade() -> None:
    """Drop PostgreSQL RLS policies, indexes, and realtime tables."""
    if op.get_bind().dialect.name == "postgresql":
        for table in ("render_jobs", "voice_sessions"):
            op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_render_jobs_user_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_task_id", table_name="render_jobs")
    op.drop_table("render_jobs")

    op.drop_index("ix_call_records_user_id", table_name="call_records")
    op.drop_table("call_records")

    op.drop_index("ix_transcripts_retention_until", table_name="transcripts")
    op.drop_index("ix_transcripts_ts", table_name="transcripts")
    op.drop_index("ix_transcripts_session_id", table_name="transcripts")
    op.drop_table("transcripts")

    op.drop_index("ix_voice_sessions_user_id", table_name="voice_sessions")
    op.drop_index("ix_voice_sessions_task_id", table_name="voice_sessions")
    op.drop_table("voice_sessions")
