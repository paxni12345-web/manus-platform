"""Create learning_proposals, learning_lineage, and learning_consents tables.

Revision ID: 0029
Revises: 0031
Create Date: 2026-11-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0029"
down_revision = "0031"
branch_labels = None
depends_on = None

_BYPASS = "current_setting('app.bypass_rls', true) = 'true'"
_CUR_USER = "current_setting('app.current_user_id', true)"
_OWNER_DIRECT = f"{_BYPASS} OR owner = {_CUR_USER}"


def upgrade() -> None:
    """Create learning tables, indexes, and PostgreSQL RLS policies."""
    op.create_table(
        "learning_proposals",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("owner", sa.String(length=26), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column(
            "title", sa.String(length=160), nullable=False, server_default="Proposal"
        ),
        sa.Column("body_ref", sa.String(length=256), nullable=False),
        sa.Column("summary", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column(
            "status", sa.String(length=32), nullable=False, server_default="pending"
        ),
        sa.Column("eval_delta", sa.Float(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_learning_proposals"),
    )
    op.create_index("ix_learning_proposals_owner", "learning_proposals", ["owner"])
    op.create_index("ix_learning_proposals_status", "learning_proposals", ["status"])

    op.create_table(
        "learning_lineage",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("proposal_id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=64), nullable=False),
        sa.Column(
            "flagged_for_forget",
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
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["learning_proposals.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_learning_lineage"),
        sa.UniqueConstraint(
            "proposal_id", "task_id", name="uq_learning_lineage_proposal_task"
        ),
    )
    op.create_index(
        "ix_learning_lineage_proposal_id", "learning_lineage", ["proposal_id"]
    )
    op.create_index("ix_learning_lineage_task_id", "learning_lineage", ["task_id"])

    op.create_table(
        "learning_consents",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("owner", sa.String(length=26), nullable=False),
        sa.Column("org_id", sa.String(length=64), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "allow_skills", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "allow_playbooks", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "allow_lessons", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "allow_macros", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_learning_consents"),
        sa.UniqueConstraint("owner", name="uq_learning_consents_owner"),
    )
    op.create_index("ix_learning_consents_owner", "learning_consents", ["owner"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE learning_proposals ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE learning_proposals FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_learning_proposals ON learning_proposals "
            f"USING ({_OWNER_DIRECT}) WITH CHECK ({_OWNER_DIRECT})"
        )
        op.execute("ALTER TABLE learning_consents ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE learning_consents FORCE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation_learning_consents ON learning_consents "
            f"USING ({_OWNER_DIRECT}) WITH CHECK ({_OWNER_DIRECT})"
        )


def downgrade() -> None:
    """Drop PostgreSQL RLS policies, indexes, and learning tables."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_learning_consents "
            "ON learning_consents"
        )
        op.execute("ALTER TABLE learning_consents DISABLE ROW LEVEL SECURITY")
        op.execute(
            "DROP POLICY IF EXISTS tenant_isolation_learning_proposals "
            "ON learning_proposals"
        )
        op.execute("ALTER TABLE learning_proposals DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_learning_consents_owner", table_name="learning_consents")
    op.drop_table("learning_consents")

    op.drop_index("ix_learning_lineage_task_id", table_name="learning_lineage")
    op.drop_index("ix_learning_lineage_proposal_id", table_name="learning_lineage")
    op.drop_table("learning_lineage")

    op.drop_index("ix_learning_proposals_status", table_name="learning_proposals")
    op.drop_index("ix_learning_proposals_owner", table_name="learning_proposals")
    op.drop_table("learning_proposals")
