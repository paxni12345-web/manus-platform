"""Unit tests for MLOpsRepository: trajectory deletion updates dataset_members."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.mlops import ConsentScope, RolloutStage
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.dataset import DatasetMemberModel, DatasetModel  # noqa: F401
from packages.db.models.experiment_run import ExperimentRunModel  # noqa: F401
from packages.db.models.prompt_version import PromptVersionModel  # noqa: F401
from packages.db.models.rollout import RolloutModel  # noqa: F401
from packages.db.models.training_run import TrainingRunModel  # noqa: F401
from packages.db.models.trajectory_index import TrajectoryIndexModel  # noqa: F401
from packages.db.repositories.mlops_repo import MLOpsRepository


@pytest.mark.asyncio
async def test_mlops_repo_delete_trajectory_updates_dataset_members() -> None:
    """Deleting/revoking a trajectory removes dataset_members and updates row_count."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = MLOpsRepository(session)
            t1 = await repo.create_trajectory(
                task_id="task-1",
                owner_hash="owner_hash_0123456789abcdef",
                region="ap-southeast-1",
                consent_scope=ConsentScope.training_redacted,
                storage_key="s3://mlops/traj/t1.json",
            )
            t2 = await repo.create_trajectory(
                task_id="task-2",
                owner_hash="owner_hash_fedcba9876543210",
                region="ap-southeast-1",
                consent_scope=ConsentScope.research_internal,
                storage_key="s3://mlops/traj/t2.json",
            )
            ds = await repo.create_dataset(
                name="agent-sft",
                version="v1.0.0",
                recipe={"min_steps": 2},
                card_key="s3://mlops/cards/agent-sft-v1.md",
                created_by="researcher-1",
                trajectory_ids=[t1.id, t2.id],
            )
            assert ds.row_count == 2
            assert len(await repo.list_dataset_members(ds.id)) == 2

            removed = await repo.revoke_or_delete_trajectory(t1.id)
            assert removed == 1

            refreshed_ds = await repo.get_dataset(ds.id)
            assert refreshed_ds is not None
            assert refreshed_ds.row_count == 1
            members = await repo.list_dataset_members(ds.id)
            assert [m.trajectory_id for m in members] == [t2.id]

            refreshed_t1 = await repo.get_trajectory(t1.id)
            assert refreshed_t1 is not None
            assert refreshed_t1.deleted_at is not None
            assert refreshed_t1.consent_scope == ConsentScope.none.value

            run = await repo.create_training_run(
                spec={"base_model": "qwen2.5", "method": "sft"}
            )
            updated = await repo.update_training_run(
                run.id,
                state="completed",
                checkpoint_ref="s3://ckpt/1",
                cost=Decimal("12.50"),
            )
            assert updated.state == "completed"

            exp = await repo.create_experiment_run(
                name="sft-exp",
                params={"lr": 1e-4},
                metrics={"pass_rate": 0.91},
                artifacts=["s3://art/1"],
                seed=42,
                commit="abcdef1",
            )
            assert exp.seed == 42

            rollout = await repo.create_rollout(
                subject_type="model", subject_ref="qwen-sft-v1"
            )
            promoted = await repo.update_rollout_stage(
                rollout.id, stage=RolloutStage.canary
            )
            assert promoted.stage == RolloutStage.canary.value

            pv = await repo.create_prompt_version(
                name="planner",
                version="v2",
                body_ref="s3://prompts/planner-v2.txt",
                eval_ref="s3://evals/planner-v2.json",
                owner="ml-team",
            )
            assert pv.status == "draft"
            await session.commit()
    finally:
        await close_engine(engine)
