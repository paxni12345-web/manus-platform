"""Create agent_runs and blackboard_entries tables for multi-agent execution.

Revision ID: 0031
Revises: 0030
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None

_TASK_OWNER = (
    "current_setting('app.bypass_rls', true) = 'true' "
    "OR EXISTS (SELECT 1 FROM tasks t "
    "WHERE t.id = task_id AND t.user_id = current_setting('app.current_user_id', true))"
)


def upgrade() -> None:
    """Create agent_runs and blackboard_entries tables, indexes, and PG RLS."""
    _json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("parent_id", sa.String(length=26), nullable=True),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="pending"
        ),
        sa.Column("cost", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["agent_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_agent_runs"),
    )
    op.create_index("ix_agent_runs_task_id", "agent_runs", ["task_id"])
    op.create_index("ix_agent_runs_parent_id", "agent_runs", ["parent_id"])

    op.create_table(
        "blackboard_entries",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("author_role", sa.String(length=64), nullable=False),
        sa.Column("value_ref", sa.Text(), nullable=False),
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
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_blackboard_entries"),
        sa.UniqueConstraint("task_id", "key", name="uq_blackboard_entries_task_key"),
    )
    op.create_index("ix_blackboard_entries_task_id", "blackboard_entries", ["task_id"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE agent_runs FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_agent_runs ON agent_runs "
            f"USING ({_TASK_OWNER}) WITH CHECK ({_TASK_OWNER})"
        )
        op.execute("ALTER TABLE blackboard_entries ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE blackboard_entries FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_blackboard_entries ON blackboard_entries "
            f"USING ({_TASK_OWNER}) WITH CHECK ({_TASK_OWNER})"
        )


def downgrade() -> None:
    """Drop PostgreSQL RLS policies, indexes, and multi-agent tables."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_blackboard_entries "
            "ON blackboard_entries"
        )
        op.execute("ALTER TABLE blackboard_entries DISABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_agent_runs ON agent_runs")
        op.execute("ALTER TABLE agent_runs DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_blackboard_entries_task_id", table_name="blackboard_entries")
    op.drop_table("blackboard_entries")

    op.drop_index("ix_agent_runs_parent_id", table_name="agent_runs")
    op.drop_index("ix_agent_runs_task_id", table_name="agent_runs")
    op.drop_table("agent_runs")
