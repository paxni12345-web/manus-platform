"""Async repository for task persistence, atomic state transitions, and heartbeats.

Callers: API task endpoints, worker task runner, stale recovery reaper, UnitOfWork.
Constraints: Validates ALLOWED_TASK_TRANSITIONS; uses CAS UPDATE WHERE status=from.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.task import (
    TERMINAL_TASK_STATUSES,
    TaskMode,
    TaskStatus,
    validate_task_transition,
)
from packages.db.models import TaskModel
from packages.db.repositories.base import BaseRepo, KeysetPage, cursor_rowcount

_ACTIVE_STATUSES: tuple[str, ...] = (
    TaskStatus.queued.value,
    TaskStatus.running.value,
    TaskStatus.waiting_user.value,
)


class TaskRepository(BaseRepo[TaskModel]):
    """Repository managing task lifecycles, budgets, and heartbeat monitoring."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, TaskModel)

    async def create(
        self,
        *,
        user_id: str,
        title: str,
        prompt: str,
        mode: TaskMode = TaskMode.fast,
        budget_usd: Decimal = Decimal("1.00"),
        budget_max_steps: int = 80,
        budget_max_seconds: int = 1800,
        status: TaskStatus = TaskStatus.queued,
        task_id: str | None = None,
    ) -> TaskModel:
        """Create and flush a new task row with validated Cost Guard budget limits."""
        if isinstance(cast(object, budget_usd), bool | float) or budget_usd <= Decimal(
            "0"
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "budget_usd must be a positive Decimal"
            )
        if budget_max_steps <= 0 or budget_max_seconds <= 0:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "budget_max_steps and budget_max_seconds must be > 0",
            )
        task = TaskModel(
            id=task_id or new_ulid(),
            user_id=user_id,
            title=title,
            prompt=prompt,
            mode=mode.value,
            status=status.value,
            budget_usd=budget_usd,
            budget_max_steps=budget_max_steps,
            budget_max_seconds=budget_max_seconds,
            spent_usd=Decimal("0"),
        )
        return await self.add(task)

    async def get_for_user(self, task_id: str, user_id: str) -> TaskModel | None:
        """Fetch a task scoped to user_id so cross-tenant access returns None."""
        stmt = select(TaskModel).where(
            TaskModel.id == task_id,
            TaskModel.user_id == user_id,
        )
        return await self.session.scalar(stmt)

    async def list_by_user(
        self,
        user_id: str,
        *,
        status: TaskStatus | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> KeysetPage[TaskModel]:
        """List a user's tasks newest-first via keyset pagination."""
        criteria: list[Any] = [TaskModel.user_id == user_id]
        if status is not None:
            criteria.append(TaskModel.status == status.value)
        return await self.paginate(
            cursor=cursor,
            limit=limit,
            criteria=criteria,
            order_column=TaskModel.created_at,
            id_column=TaskModel.id,
            descending=True,
        )

    async def count_active_by_user(self, user_id: str) -> int:
        """Count queued, running, and waiting_user tasks owned by user_id."""
        stmt = select(func.count(TaskModel.id)).where(
            TaskModel.user_id == user_id,
            TaskModel.status.in_(_ACTIVE_STATUSES),
        )
        return int((await self.session.scalar(stmt)) or 0)

    async def transition(
        self,
        task_id: str,
        expected_from: TaskStatus,
        target: TaskStatus,
        *,
        sandbox_id: str | None = None,
        finished_at: datetime | None = None,
    ) -> TaskModel | None:
        """Atomically transition status if valid and current status == expected_from."""
        validate_task_transition(expected_from, target)

        now = utc_now()
        values: dict[str, Any] = {"status": target.value}
        if sandbox_id is not None:
            values["sandbox_id"] = sandbox_id
        if target == TaskStatus.running:
            values["last_heartbeat_at"] = now
        if target in TERMINAL_TASK_STATUSES:
            values["finished_at"] = finished_at or now

        stmt = (
            update(TaskModel)
            .where(
                TaskModel.id == task_id,
                TaskModel.status == expected_from.value,
            )
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            return None

        return await self.session.scalar(
            select(TaskModel)
            .where(TaskModel.id == task_id)
            .execution_options(populate_existing=True)
        )

    async def touch_heartbeat(
        self, task_id: str, *, now: datetime | None = None
    ) -> bool:
        """Refresh last_heartbeat_at for a currently running task."""
        stmt = (
            update(TaskModel)
            .where(
                TaskModel.id == task_id,
                TaskModel.status == TaskStatus.running.value,
            )
            .values(last_heartbeat_at=now or utc_now())
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return bool(cursor_rowcount(result))

    async def find_stale_running(
        self, older_than: datetime, *, limit: int = 100
    ) -> list[TaskModel]:
        """Find running tasks whose effective heartbeat predates older_than."""
        effective_hb = func.coalesce(TaskModel.last_heartbeat_at, TaskModel.created_at)
        stmt = (
            select(TaskModel)
            .where(
                TaskModel.status == TaskStatus.running.value,
                effective_hb < older_than,
            )
            .order_by(effective_hb.asc(), TaskModel.id.asc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def add_spend(self, task_id: str, delta_usd: Decimal) -> Decimal:
        """Atomically increment spent_usd on a task and return the new total."""
        if isinstance(cast(object, delta_usd), bool | float) or delta_usd < Decimal(
            "0"
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "delta_usd must be a non-negative Decimal",
            )
        stmt = (
            update(TaskModel)
            .where(TaskModel.id == task_id)
            .values(spent_usd=TaskModel.spent_usd + delta_usd)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if not cursor_rowcount(result):
            raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found")
        updated = await self.session.scalar(
            select(TaskModel.spent_usd).where(TaskModel.id == task_id)
        )
        return updated if updated is not None else Decimal("0")

    async def set_share_token_hash(self, task_id: str, token_hash: str) -> bool:
        """Attach a hashed public replay share token to a task."""
        stmt = (
            update(TaskModel)
            .where(TaskModel.id == task_id)
            .values(share_token_hash=token_hash)
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return bool(cursor_rowcount(result))

    async def get_by_share_token_hash(self, token_hash: str) -> TaskModel | None:
        """Look up a shared task by hashed public share token."""
        stmt = select(TaskModel).where(TaskModel.share_token_hash == token_hash)
        return await self.session.scalar(stmt)


__all__ = ["TaskRepository"]
