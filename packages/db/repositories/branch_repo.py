"""Async repository for sandbox branches and time-travel snapshots.

Callers: API routers, branch worker, retention/cleanup jobs, and UnitOfWork.
Constraints: Portable across PostgreSQL and SQLite; deletes cleanly by task_id.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.sandbox_ext2 import BranchState
from packages.db.models.sandbox_branch import SandboxBranchModel, SandboxSnapshotModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class BranchRepository(BaseRepo[SandboxBranchModel]):
    """Repository managing sandbox_branches and sandbox_snapshots persistence."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SandboxBranchModel)

    async def create_branch(
        self,
        *,
        task_id: str,
        snapshot_id: str,
        parent_id: str | None = None,
        state: BranchState = BranchState.pending,
        score: float = 0.0,
        cost: Decimal = Decimal("0.000000"),
        budget_usd: Decimal = Decimal("0.500000"),
        max_steps: int = 25,
        label: str = "",
        branch_id: str | None = None,
    ) -> SandboxBranchModel:
        """Persist a newly forked sandbox branch record."""
        branch = SandboxBranchModel(
            id=branch_id or new_ulid(),
            task_id=task_id,
            parent_id=parent_id,
            snapshot_id=snapshot_id,
            state=state.value,
            score=score,
            cost=cost,
            budget_usd=budget_usd,
            max_steps=max_steps,
            label=label,
        )
        return await self.add(branch)

    async def get_branch(self, branch_id: str) -> SandboxBranchModel | None:
        """Fetch a single branch by ID."""
        return await self.get(branch_id)

    async def list_branches(self, task_id: str) -> list[SandboxBranchModel]:
        """List all branches belonging to a task ordered by creation time."""
        stmt = (
            select(SandboxBranchModel)
            .where(SandboxBranchModel.task_id == task_id)
            .order_by(SandboxBranchModel.created_at.asc(), SandboxBranchModel.id.asc())
        )
        rows = await self.session.scalars(stmt)
        return list(rows.all())

    async def update_branch_state(
        self,
        branch_id: str,
        state: BranchState,
        *,
        score: float | None = None,
        cost: Decimal | None = None,
    ) -> SandboxBranchModel | None:
        """Update branch lifecycle state and optional evaluation score/cost."""
        values: dict[str, Any] = {"state": state.value}
        if score is not None:
            values["score"] = score
        if cost is not None:
            values["cost"] = cost

        stmt = (
            update(SandboxBranchModel)
            .where(SandboxBranchModel.id == branch_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            return None
        return await self.session.scalar(
            select(SandboxBranchModel)
            .where(SandboxBranchModel.id == branch_id)
            .execution_options(populate_existing=True)
        )

    async def select_branch(
        self, task_id: str, branch_id: str
    ) -> SandboxBranchModel | None:
        """Mark branch_id as selected and discard sibling non-selected branches."""
        target = await self.session.scalar(
            select(SandboxBranchModel).where(
                SandboxBranchModel.id == branch_id,
                SandboxBranchModel.task_id == task_id,
            )
        )
        if target is None:
            return None

        await self.session.execute(
            update(SandboxBranchModel)
            .where(
                SandboxBranchModel.task_id == task_id,
                SandboxBranchModel.id != branch_id,
                SandboxBranchModel.state != BranchState.discarded.value,
            )
            .values(state=BranchState.discarded.value)
            .execution_options(synchronize_session=False)
        )
        return await self.update_branch_state(branch_id, BranchState.selected)

    async def create_snapshot(
        self,
        *,
        task_id: str,
        step_seq: int,
        storage_key: str,
        parent_snapshot_id: str | None = None,
        size: int = 0,
        file_count: int = 0,
        snapshot_id: str | None = None,
    ) -> SandboxSnapshotModel:
        """Persist a sandbox snapshot metadata record."""
        snap = SandboxSnapshotModel(
            id=snapshot_id or new_ulid(),
            task_id=task_id,
            step_seq=step_seq,
            storage_key=storage_key,
            parent_snapshot_id=parent_snapshot_id,
            size=size,
            file_count=file_count,
        )
        self.session.add(snap)
        await self.session.flush()
        return snap

    async def get_snapshot(self, snapshot_id: str) -> SandboxSnapshotModel | None:
        """Fetch a single snapshot by ID."""
        return await self.session.scalar(
            select(SandboxSnapshotModel).where(SandboxSnapshotModel.id == snapshot_id)
        )

    async def list_snapshots(self, task_id: str) -> list[SandboxSnapshotModel]:
        """List all snapshots for a task ordered by step sequence."""
        stmt = (
            select(SandboxSnapshotModel)
            .where(SandboxSnapshotModel.task_id == task_id)
            .order_by(
                SandboxSnapshotModel.step_seq.asc(),
                SandboxSnapshotModel.created_at.asc(),
            )
        )
        rows = await self.session.scalars(stmt)
        return list(rows.all())

    async def delete_by_task(self, task_id: str) -> tuple[int, int]:
        """Delete all branches and snapshots for task_id."""
        branch_res = await self.session.execute(
            delete(SandboxBranchModel).where(SandboxBranchModel.task_id == task_id)
        )
        snap_res = await self.session.execute(
            delete(SandboxSnapshotModel).where(SandboxSnapshotModel.task_id == task_id)
        )
        await self.session.flush()
        return cursor_rowcount(branch_res), cursor_rowcount(snap_res)


__all__ = ["BranchRepository"]
