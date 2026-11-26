"""Async repository for E22 MLOps models and dataset lineage propagation.

Callers: apps.api.routers.admin_mlops, apps.worker.mlops_worker, consent_sweeper.
Constraints: Deleting/revoking a trajectory updates dataset_members and row_count.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any, TypeVar

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.mlops import ConsentScope, RolloutStage
from packages.db.models.dataset import DatasetMemberModel, DatasetModel
from packages.db.models.experiment_run import ExperimentRunModel
from packages.db.models.prompt_version import PromptVersionModel
from packages.db.models.rollout import RolloutModel
from packages.db.models.training_run import TrainingRunModel
from packages.db.models.trajectory_index import TrajectoryIndexModel
from packages.db.repositories.base import cursor_rowcount

_M = TypeVar("_M")


class MLOpsRepository:
    """Repository managing E22 trajectories, datasets, runs, rollouts, and prompts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _flush_add(self, model: _M) -> _M:
        self.session.add(model)
        await self.session.flush()
        return model

    async def create_trajectory(
        self,
        *,
        task_id: str,
        owner_hash: str,
        region: str,
        consent_scope: ConsentScope,
        storage_key: str,
        step_count: int = 0,
        outcome: str = "unknown",
        redacted: bool = True,
    ) -> TrajectoryIndexModel:
        """Persist a redacted trajectory index row."""
        if consent_scope == ConsentScope.none:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Explicit consent required for trajectory."
            )
        return await self._flush_add(
            TrajectoryIndexModel(
                id=new_ulid(),
                task_id=task_id,
                owner_hash=owner_hash,
                region=region,
                consent_scope=consent_scope.value,
                storage_key=storage_key,
                step_count=step_count,
                outcome=outcome,
                redacted=redacted,
            )
        )

    async def get_trajectory(self, trajectory_id: str) -> TrajectoryIndexModel | None:
        """Fetch a trajectory index row by ID."""
        return await self.session.get(TrajectoryIndexModel, trajectory_id)

    async def _purge_members(self, traj_ids: Sequence[str]) -> int:
        ds_q = select(DatasetMemberModel.dataset_id).where(
            DatasetMemberModel.trajectory_id.in_(traj_ids)
        )
        affected_ds = list((await self.session.execute(ds_q)).scalars().all())
        del_q = delete(DatasetMemberModel).where(
            DatasetMemberModel.trajectory_id.in_(traj_ids)
        )
        removed = cursor_rowcount(await self.session.execute(del_q))
        for ds_id in set(affected_ds):
            cnt_q = select(func.count()).where(DatasetMemberModel.dataset_id == ds_id)
            cnt = int((await self.session.execute(cnt_q)).scalar_one() or 0)
            await self.session.execute(
                update(DatasetModel)
                .where(DatasetModel.id == ds_id)
                .values(row_count=cnt)
            )
        await self.session.flush()
        return removed

    async def revoke_or_delete_trajectory(self, trajectory_id: str) -> int:
        """Soft-delete trajectory, clear consent, and remove dataset_members."""
        traj = await self.get_trajectory(trajectory_id)
        if traj is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Trajectory not found.")
        traj.deleted_at = utc_now()
        traj.consent_scope = ConsentScope.none.value
        return await self._purge_members([trajectory_id])

    async def revoke_by_owner(self, owner_hash: str) -> int:
        """Revoke active trajectories for owner_hash and update dataset lineage."""
        tq = select(TrajectoryIndexModel.id).where(
            TrajectoryIndexModel.owner_hash == owner_hash,
            TrajectoryIndexModel.deleted_at.is_(None),
        )
        traj_ids = list((await self.session.execute(tq)).scalars().all())
        if not traj_ids:
            return 0
        await self.session.execute(
            update(TrajectoryIndexModel)
            .where(TrajectoryIndexModel.id.in_(traj_ids))
            .values(deleted_at=utc_now(), consent_scope=ConsentScope.none.value)
        )
        await self._purge_members(traj_ids)
        return len(traj_ids)

    async def create_dataset(
        self,
        *,
        name: str,
        version: str,
        recipe: dict[str, Any],
        card_key: str,
        created_by: str,
        trajectory_ids: Sequence[str] = (),
    ) -> DatasetModel:
        """Create a versioned dataset and link its member trajectories."""
        ds = DatasetModel(
            id=new_ulid(),
            name=name,
            version=version,
            recipe=dict(recipe),
            card_key=card_key,
            row_count=len(trajectory_ids),
            created_by=created_by,
        )
        await self._flush_add(ds)
        for tid in trajectory_ids:
            self.session.add(DatasetMemberModel(dataset_id=ds.id, trajectory_id=tid))
        await self.session.flush()
        return ds

    async def get_dataset(self, dataset_id: str) -> DatasetModel | None:
        """Fetch a dataset by ID."""
        return await self.session.get(DatasetModel, dataset_id)

    async def list_dataset_members(self, dataset_id: str) -> list[DatasetMemberModel]:
        """Return all member links for a dataset."""
        q = select(DatasetMemberModel).where(
            DatasetMemberModel.dataset_id == dataset_id
        )
        return list((await self.session.execute(q)).scalars().all())

    async def create_training_run(
        self, *, spec: dict[str, Any], provider: str = "local_trl"
    ) -> TrainingRunModel:
        """Create a queued training run record."""
        return await self._flush_add(
            TrainingRunModel(
                id=new_ulid(), spec=dict(spec), provider=provider, state="queued"
            )
        )

    async def update_training_run(
        self,
        run_id: str,
        *,
        state: str | None = None,
        checkpoint_ref: str | None = None,
        cost: Decimal | None = None,
        started_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> TrainingRunModel:
        """Update training run progress, checkpoint, or cost."""
        run = await self.session.get(TrainingRunModel, run_id)
        if run is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Training run not found.")
        updates = {
            "state": state,
            "checkpoint_ref": checkpoint_ref,
            "cost": cost,
            "started_at": started_at,
            "ended_at": ended_at,
        }
        for k, v in updates.items():
            if v is not None:
                setattr(run, k, v)
        await self.session.flush()
        return run

    async def create_experiment_run(
        self,
        *,
        name: str,
        params: dict[str, Any],
        metrics: dict[str, Any],
        artifacts: Sequence[str],
        seed: int,
        commit: str,
    ) -> ExperimentRunModel:
        """Record a reproducible experiment run."""
        return await self._flush_add(
            ExperimentRunModel(
                id=new_ulid(),
                name=name,
                params=dict(params),
                metrics=dict(metrics),
                artifacts=list(artifacts),
                seed=seed,
                commit=commit,
            )
        )

    async def create_rollout(
        self,
        *,
        subject_type: str,
        subject_ref: str,
        stage: RolloutStage = RolloutStage.shadow,
        guardrails: dict[str, Any] | None = None,
        state: str = "active",
    ) -> RolloutModel:
        """Create a progressive rollout record."""
        return await self._flush_add(
            RolloutModel(
                id=new_ulid(),
                subject_type=subject_type,
                subject_ref=subject_ref,
                stage=stage.value,
                guardrails=dict(guardrails or {}),
                state=state,
                updated_at=utc_now(),
            )
        )

    async def update_rollout_stage(
        self, rollout_id: str, *, stage: RolloutStage, state: str | None = None
    ) -> RolloutModel:
        """Transition rollout stage and update timestamp."""
        rollout = await self.session.get(RolloutModel, rollout_id)
        if rollout is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Rollout not found.")
        rollout.stage = stage.value
        if state is not None:
            rollout.state = state
        rollout.updated_at = utc_now()
        await self.session.flush()
        return rollout

    async def create_prompt_version(
        self,
        *,
        name: str,
        version: str,
        body_ref: str,
        eval_ref: str,
        owner: str,
        status: str = "draft",
    ) -> PromptVersionModel:
        """Register a versioned prompt entry."""
        return await self._flush_add(
            PromptVersionModel(
                id=new_ulid(),
                name=name,
                version=version,
                body_ref=body_ref,
                eval_ref=eval_ref,
                owner=owner,
                status=status,
            )
        )


__all__ = ["MLOpsRepository"]
