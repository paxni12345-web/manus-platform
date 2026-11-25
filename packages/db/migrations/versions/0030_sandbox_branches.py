"""Create sandbox_branches and sandbox_snapshots tables.

Revision ID: 0030
Revises: 0023
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0030"
down_revision = "0023"
branch_labels = None
depends_on = None

_TASK_OWNER_PREDICATE = (
    "current_setting('app.bypass_rls', true) = 'true' OR EXISTS ("
    "SELECT 1 FROM tasks t WHERE t.id = task_id "
    "AND t.user_id = current_setting('app.current_user_id', true))"
)


def upgrade() -> None:
    """Create sandbox_branches, sandbox_snapshots, indexes, and PG RLS policies."""
    op.create_table(
        "sandbox_branches",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("parent_id", sa.String(length=26), nullable=True),
        sa.Column("snapshot_id", sa.String(length=26), nullable=False),
        sa.Column(
            "state", sa.String(length=32), nullable=False, server_default="pending"
        ),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("cost", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.Column(
            "budget_usd", sa.Numeric(12, 6), nullable=False, server_default="0.5"
        ),
        sa.Column("max_steps", sa.Integer(), nullable=False, server_default="25"),
        sa.Column("label", sa.String(length=128), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_sandbox_branches"),
    )
    op.create_index("ix_sandbox_branches_task_id", "sandbox_branches", ["task_id"])
    op.create_index("ix_sandbox_branches_parent_id", "sandbox_branches", ["parent_id"])
    op.create_index(
        "ix_sandbox_branches_snapshot_id", "sandbox_branches", ["snapshot_id"]
    )
    op.create_index("ix_sandbox_branches_state", "sandbox_branches", ["state"])
    op.create_index(
        "ix_sandbox_branches_task_state",
        "sandbox_branches",
        ["task_id", "state"],
    )

    op.create_table(
        "sandbox_snapshots",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("step_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("storage_key", sa.String(length=256), nullable=False),
        sa.Column("parent_snapshot_id", sa.String(length=26), nullable=True),
        sa.Column("size", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("file_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_sandbox_snapshots"),
        sa.UniqueConstraint(
            "task_id",
            "step_seq",
            "storage_key",
            name="uq_sandbox_snapshots_task_step_key",
        ),
    )
    op.create_index("ix_sandbox_snapshots_task_id", "sandbox_snapshots", ["task_id"])
    op.create_index(
        "ix_sandbox_snapshots_task_step",
        "sandbox_snapshots",
        ["task_id", "step_seq"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE sandbox_branches ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE sandbox_branches FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_sandbox_branches ON sandbox_branches "
            f"USING ({_TASK_OWNER_PREDICATE}) WITH CHECK ({_TASK_OWNER_PREDICATE})"
        )
        op.execute("ALTER TABLE sandbox_snapshots ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE sandbox_snapshots FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_sandbox_snapshots ON sandbox_snapshots "
            f"USING ({_TASK_OWNER_PREDICATE}) WITH CHECK ({_TASK_OWNER_PREDICATE})"
        )


def downgrade() -> None:
    """Drop PostgreSQL RLS policies, indexes, and sandbox branch/snapshot tables."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_sandbox_snapshots "
            "ON sandbox_snapshots"
        )
        op.execute("ALTER TABLE sandbox_snapshots DISABLE ROW LEVEL SECURITY")
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_sandbox_branches "
            "ON sandbox_branches"
        )
        op.execute("ALTER TABLE sandbox_branches DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_sandbox_snapshots_task_step", table_name="sandbox_snapshots")
    op.drop_index("ix_sandbox_snapshots_task_id", table_name="sandbox_snapshots")
    op.drop_table("sandbox_snapshots")

    op.drop_index("ix_sandbox_branches_task_state", table_name="sandbox_branches")
    op.drop_index("ix_sandbox_branches_state", table_name="sandbox_branches")
    op.drop_index("ix_sandbox_branches_snapshot_id", table_name="sandbox_branches")
    op.drop_index("ix_sandbox_branches_parent_id", table_name="sandbox_branches")
    op.drop_index("ix_sandbox_branches_task_id", table_name="sandbox_branches")
    op.drop_table("sandbox_branches")
