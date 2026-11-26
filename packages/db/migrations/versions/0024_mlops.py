"""Create E22 MLOps tables: trajectory_index, datasets, runs, rollouts, prompts.

Revision ID: 0024
Revises: 0021
Create Date: 2026-11-26
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0021"
branch_labels = None
depends_on = None

_TS_NOW = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    """Create all E22 MLOps tables and indexes."""
    op.create_table(
        "trajectory_index",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("task_id", sa.String(128), nullable=False),
        sa.Column("owner_hash", sa.String(128), nullable=False),
        sa.Column("region", sa.String(32), nullable=False),
        sa.Column(
            "consent_scope", sa.String(32), nullable=False, server_default="eval_only"
        ),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("step_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("outcome", sa.String(32), nullable=False, server_default="unknown"),
        sa.Column("redacted", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_trajectory_index"),
    )
    op.create_index("ix_trajectory_index_task_id", "trajectory_index", ["task_id"])
    op.create_index(
        "ix_trajectory_index_owner_hash", "trajectory_index", ["owner_hash"]
    )
    op.create_index(
        "ix_trajectory_index_consent_scope", "trajectory_index", ["consent_scope"]
    )

    op.create_table(
        "datasets",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("recipe", sa.JSON(), nullable=False),
        sa.Column("card_key", sa.String(512), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.String(128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_datasets"),
    )
    op.create_index(
        "uq_datasets_name_version", "datasets", ["name", "version"], unique=True
    )

    op.create_table(
        "dataset_members",
        sa.Column("dataset_id", sa.String(26), nullable=False),
        sa.Column("trajectory_id", sa.String(26), nullable=False),
        sa.Column(
            "added_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["dataset_id"], ["datasets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["trajectory_id"], ["trajectory_index.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint(
            "dataset_id", "trajectory_id", name="pk_dataset_members"
        ),
    )
    op.create_index(
        "ix_dataset_members_trajectory", "dataset_members", ["trajectory_id"]
    )

    op.create_table(
        "training_runs",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("spec", sa.JSON(), nullable=False),
        sa.Column(
            "provider", sa.String(64), nullable=False, server_default="local_trl"
        ),
        sa.Column("state", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("checkpoint_ref", sa.String(512), nullable=True),
        sa.Column("cost", sa.Numeric(12, 6), nullable=False, server_default="0.000000"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_training_runs"),
    )
    op.create_index("ix_training_runs_state", "training_runs", ["state"])

    op.create_table(
        "experiment_runs",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("params", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("artifacts", sa.JSON(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("commit", sa.String(64), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_experiment_runs"),
    )
    op.create_index("ix_experiment_runs_name", "experiment_runs", ["name"])

    op.create_table(
        "rollouts",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("subject_type", sa.String(32), nullable=False),
        sa.Column("subject_ref", sa.String(160), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False, server_default="shadow"),
        sa.Column("guardrails", sa.JSON(), nullable=False),
        sa.Column("state", sa.String(32), nullable=False, server_default="active"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rollouts"),
    )
    op.create_index("ix_rollouts_subject", "rollouts", ["subject_type", "subject_ref"])
    op.create_index("ix_rollouts_stage", "rollouts", ["stage"])

    op.create_table(
        "prompt_versions",
        sa.Column("id", sa.String(26), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("body_ref", sa.String(512), nullable=False),
        sa.Column("eval_ref", sa.String(512), nullable=False),
        sa.Column("owner", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_TS_NOW,
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_prompt_versions"),
    )
    op.create_index(
        "uq_prompt_versions_name_version",
        "prompt_versions",
        ["name", "version"],
        unique=True,
    )


def downgrade() -> None:
    """Drop all E22 MLOps tables and indexes in reverse dependency order."""
    op.drop_index("uq_prompt_versions_name_version", table_name="prompt_versions")
    op.drop_table("prompt_versions")
    op.drop_index("ix_rollouts_stage", table_name="rollouts")
    op.drop_index("ix_rollouts_subject", table_name="rollouts")
    op.drop_table("rollouts")
    op.drop_index("ix_experiment_runs_name", table_name="experiment_runs")
    op.drop_table("experiment_runs")
    op.drop_index("ix_training_runs_state", table_name="training_runs")
    op.drop_table("training_runs")
    op.drop_index("ix_dataset_members_trajectory", table_name="dataset_members")
    op.drop_table("dataset_members")
    op.drop_index("uq_datasets_name_version", table_name="datasets")
    op.drop_table("datasets")
    op.drop_index("ix_trajectory_index_consent_scope", table_name="trajectory_index")
    op.drop_index("ix_trajectory_index_owner_hash", table_name="trajectory_index")
    op.drop_index("ix_trajectory_index_task_id", table_name="trajectory_index")
    op.drop_table("trajectory_index")
