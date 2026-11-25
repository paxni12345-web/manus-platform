"""Async repository for multi-agent run trees and persisted blackboard entries."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.multi import AgentRunStatus
from packages.db.models.agent_run import AgentRunModel, BlackboardEntryModel
from packages.db.repositories.base import BaseRepo


class AgentRunRepository(BaseRepo[AgentRunModel]):
    """Repository managing agent_runs trees and blackboard_entries CRUD."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AgentRunModel)

    async def create_run(
        self,
        *,
        task_id: str,
        role: str,
        parent_id: str | None = None,
        state: AgentRunStatus = AgentRunStatus.pending,
        cost: Decimal = Decimal("0"),
        started_at: datetime | None = None,
        run_id: str | None = None,
    ) -> AgentRunModel:
        """Create and flush a new AgentRunModel node."""
        node = AgentRunModel(
            id=run_id or new_ulid(),
            task_id=task_id,
            parent_id=parent_id,
            role=role,
            state=state.value,
            cost=cost,
            started_at=started_at or utc_now(),
        )
        return await self.add(node)

    async def list_tree_for_task(self, task_id: str) -> list[AgentRunModel]:
        """Return all agent_runs for a task ordered by started_at, id."""
        stmt = (
            select(AgentRunModel)
            .where(AgentRunModel.task_id == task_id)
            .order_by(AgentRunModel.started_at.asc(), AgentRunModel.id.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def upsert_blackboard_entry(
        self,
        *,
        task_id: str,
        key: str,
        author_role: str,
        value_ref: str,
        expected_version: int | None = None,
    ) -> BlackboardEntryModel:
        """Insert or update a blackboard entry with optimistic version checking."""
        stmt = select(BlackboardEntryModel).where(
            BlackboardEntryModel.task_id == task_id,
            BlackboardEntryModel.key == key,
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            if expected_version not in (None, 0):
                raise AppError(
                    ErrorCode.INVALID_TRANSITION,
                    f"Blackboard key {key!r} does not exist.",
                )
            entry = BlackboardEntryModel(
                id=new_ulid(),
                task_id=task_id,
                key=key,
                version=1,
                author_role=author_role,
                value_ref=value_ref,
            )
            self.session.add(entry)
            await self.session.flush()
            return entry

        if expected_version != existing.version:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                f"Version conflict on {key!r}: expected {expected_version}, "
                f"actual {existing.version}.",
            )
        existing.version += 1
        existing.author_role = author_role
        existing.value_ref = value_ref
        await self.session.flush()
        return existing

    async def list_blackboard_entries(self, task_id: str) -> list[BlackboardEntryModel]:
        """Return all persisted blackboard entries for a task ordered by key."""
        stmt = (
            select(BlackboardEntryModel)
            .where(BlackboardEntryModel.task_id == task_id)
            .order_by(BlackboardEntryModel.key.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


__all__ = ["AgentRunRepository"]
