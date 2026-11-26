"""Async repository for GUI sessions and step timelines.

Callers: apps.api.services.gui_service, apps.worker.gui_worker, UnitOfWork.
Constraints: Portable across PG and SQLite; enforces unique step_index per session.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import GuiEnvKind, GuiSessionState
from packages.db.models.gui_session import GuiSessionModel, GuiStepModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class GuiSessionRepository(BaseRepo[GuiSessionModel]):
    """Repository managing GUI sessions and appended action steps."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, GuiSessionModel)

    async def create(
        self,
        *,
        task_id: str,
        user_id: str = "",
        env_kind: str = GuiEnvKind.linux_desktop.value,
        recording_key: str | None = None,
        session_id: str | None = None,
    ) -> GuiSessionModel:
        """Create a new GUI session in starting state."""
        row = GuiSessionModel(
            id=session_id or new_ulid(),
            task_id=task_id,
            user_id=user_id,
            env_kind=env_kind,
            state=GuiSessionState.starting.value,
            started_at=utc_now(),
            recording_key=recording_key,
        )
        return await self.add(row)

    async def list_by_task(self, task_id: str) -> list[GuiSessionModel]:
        """Return all GUI sessions for a task ordered by started_at."""
        stmt = (
            select(GuiSessionModel)
            .where(GuiSessionModel.task_id == task_id)
            .order_by(GuiSessionModel.started_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_user(self, user_id: str) -> list[GuiSessionModel]:
        """Return all GUI sessions owned by `user_id`."""
        stmt = (
            select(GuiSessionModel)
            .where(GuiSessionModel.user_id == user_id)
            .order_by(GuiSessionModel.started_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_state(
        self,
        session_id: str,
        state: GuiSessionState,
        *,
        takeover_reason: str | None = None,
    ) -> GuiSessionModel:
        """Update session state and optional takeover trigger reason."""
        stmt = (
            update(GuiSessionModel)
            .where(GuiSessionModel.id == session_id)
            .values(state=state.value, takeover_reason=takeover_reason)
            .execution_options(synchronize_session=False)
        )
        if not cursor_rowcount(await self.session.execute(stmt)):
            raise AppError(ErrorCode.NOT_FOUND_TASK, "GUI session not found")
        row = await self.get(session_id)
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "GUI session not found")
        await self.session.refresh(row)
        return row

    async def finish(
        self,
        session_id: str,
        *,
        state: GuiSessionState = GuiSessionState.stopped,
        recording_key: str | None = None,
        ended_at: datetime | None = None,
    ) -> GuiSessionModel:
        """Mark a GUI session as finished with ended_at timestamp."""
        now = ended_at or utc_now()
        values: dict[str, Any] = {"state": state.value, "ended_at": now}
        if recording_key is not None:
            values["recording_key"] = recording_key
        stmt = (
            update(GuiSessionModel)
            .where(GuiSessionModel.id == session_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        if not cursor_rowcount(await self.session.execute(stmt)):
            raise AppError(ErrorCode.NOT_FOUND_TASK, "GUI session not found")
        row = await self.get(session_id)
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "GUI session not found")
        await self.session.refresh(row)
        return row

    async def append_step(
        self,
        session_id: str,
        *,
        step_index: int,
        action: dict[str, Any],
        ok: bool = True,
        masked_screenshot_key: str | None = None,
        step_id: str | None = None,
    ) -> GuiStepModel:
        """Append a recorded step to `session_id`."""
        step = GuiStepModel(
            id=step_id or new_ulid(),
            session_id=session_id,
            step_index=step_index,
            action=action,
            ok=ok,
            masked_screenshot_key=masked_screenshot_key,
        )
        self.session.add(step)
        await self.session.flush()
        return step

    async def list_steps(self, session_id: str) -> list[GuiStepModel]:
        """List all recorded steps for `session_id` ordered by step_index."""
        stmt = (
            select(GuiStepModel)
            .where(GuiStepModel.session_id == session_id)
            .order_by(GuiStepModel.step_index.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_last_step_index(self, session_id: str) -> int | None:
        """Return highest persisted step_index for `session_id`, or None."""
        stmt = select(func.max(GuiStepModel.step_index)).where(
            GuiStepModel.session_id == session_id
        )
        result = await self.session.execute(stmt)
        val = result.scalar_one_or_none()
        return int(val) if val is not None else None


__all__ = ["GuiSessionRepository"]
