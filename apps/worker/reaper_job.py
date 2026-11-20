"""Periodic maintenance job: sandbox TTL sweep, approval expiry, ask_user timeout.

Callers: apps.worker.main, periodic scheduler, worker reaper unit tests.
Constraints: Uses packages.sandbox.reaper + DB repositories; cancels >24h ask_user.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Any, Final

from sqlalchemy import func, select

from apps.worker.event_bus import WorkerEventBus
from packages.contracts.common import utc_now
from packages.contracts.events.base import EventType
from packages.contracts.events.lifecycle import TaskCancelled
from packages.contracts.task import TaskStatus
from packages.db.models import EventModel, TaskModel
from packages.sandbox.reaper import ReaperReport, SandboxReaper

DEFAULT_REAPER_INTERVAL_SECONDS: Final[float] = 60.0
DEFAULT_ASK_USER_TIMEOUT_SECONDS: Final[int] = 86_400
logger = logging.getLogger(__name__)

UowFactory = Callable[[], Any]


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


@dataclass(slots=True)
class ReaperJobReport:
    """Aggregated outcome of one periodic maintenance reaper pass."""

    sandbox_report: ReaperReport = field(default_factory=ReaperReport)
    expired_approvals: int = 0
    cancelled_ask_user_task_ids: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class ReaperJob:
    """Runs sandbox reaping, overdue approval expiry, and >24h ask_user cancellation."""

    def __init__(
        self,
        *,
        uow_factory: UowFactory,
        sandbox_reaper: SandboxReaper | None = None,
        event_bus: WorkerEventBus | None = None,
        interval_seconds: float = DEFAULT_REAPER_INTERVAL_SECONDS,
        ask_user_timeout_seconds: int = DEFAULT_ASK_USER_TIMEOUT_SECONDS,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if ask_user_timeout_seconds <= 0:
            raise ValueError("ask_user_timeout_seconds must be positive")
        self._uow_factory = uow_factory
        self._sandbox_reaper = sandbox_reaper
        self._event_bus = event_bus
        self._interval_s = float(interval_seconds)
        self._ask_timeout_s = int(ask_user_timeout_seconds)
        self._clock = clock
        self._stop_event = asyncio.Event()
        self._bg_task: asyncio.Task[None] | None = None

    async def _cancel_overdue_ask_users(self, now: datetime) -> list[str]:
        cutoff = now - timedelta(seconds=self._ask_timeout_s)
        cancelled: list[str] = []
        async with self._uow_factory() as uow:
            sess = uow.session
            rows = (
                await sess.scalars(
                    select(TaskModel).where(
                        TaskModel.status == TaskStatus.waiting_user.value
                    )
                )
            ).all()
            for task in rows:
                ask_ts = await sess.scalar(
                    select(func.max(EventModel.created_at)).where(
                        EventModel.task_id == task.id,
                        EventModel.type == EventType.ask_user.value,
                    )
                )
                ref_ts = _utc(
                    ask_ts or task.last_heartbeat_at or task.created_at or now
                )
                if ref_ts > cutoff:
                    continue
                updated = await uow.tasks.transition(
                    str(task.id),
                    TaskStatus.waiting_user,
                    TaskStatus.cancelled,
                    finished_at=now,
                )
                if updated is None:
                    continue
                payload = TaskCancelled(reason="ask_user_timeout_24h").model_dump(
                    mode="json"
                )
                await uow.events.append(
                    task_id=str(task.id),
                    event_type=EventType.task_cancelled,
                    payload=payload,
                    created_at=now,
                )
                cancelled.append(str(task.id))

        if cancelled and self._event_bus is not None:
            for tid in cancelled:
                with contextlib.suppress(Exception):
                    await self._event_bus.publish_cancel(
                        tid, reason="ask_user_timeout_24h"
                    )
        return cancelled

    async def run_once(self, *, now: datetime | None = None) -> ReaperJobReport:
        """Execute one full maintenance sweep across sandboxes, approvals, ask_user."""
        ref_now = _utc(now or self._clock())
        report = ReaperJobReport()

        if self._sandbox_reaper is not None:
            try:
                report.sandbox_report = await self._sandbox_reaper.run_once()
                report.errors.extend(report.sandbox_report.errors)
            except Exception as exc:
                report.errors.append(f"sandbox_reaper: {exc}")

        try:
            async with self._uow_factory() as uow:
                report.expired_approvals = await uow.approvals.expire_due(now=ref_now)
        except Exception as exc:
            report.errors.append(f"approvals: {exc}")

        try:
            report.cancelled_ask_user_task_ids = await self._cancel_overdue_ask_users(
                ref_now
            )
        except Exception as exc:
            report.errors.append(f"ask_user: {exc}")

        if (
            report.expired_approvals
            or report.cancelled_ask_user_task_ids
            or report.sandbox_report.idle_stopped
            or report.sandbox_report.hard_deleted
            or report.sandbox_report.orphans_deleted
        ):
            logger.info(
                "Reaper pass complete: approvals=%d ask_user_cancelled=%d errors=%d",
                report.expired_approvals,
                len(report.cancelled_ask_user_task_ids),
                len(report.errors),
            )
        return report

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            await self.run_once()
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._interval_s
                )
            except TimeoutError:
                continue

    def start(self) -> asyncio.Task[None]:
        """Start periodic background maintenance loop idempotently."""
        if self._bg_task is None or self._bg_task.done():
            self._stop_event.clear()
            self._bg_task = asyncio.create_task(self._loop(), name="worker-reaper-job")
        return self._bg_task

    async def stop(self) -> None:
        """Stop background maintenance loop cleanly."""
        self._stop_event.set()
        if self._bg_task is not None:
            self._bg_task.cancel()
            await asyncio.gather(self._bg_task, return_exceptions=True)
            self._bg_task = None

    async def __aenter__(self) -> ReaperJob:
        self.start()
        return self

    async def __aexit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
    ) -> None:
        await self.stop()


__all__ = [
    "DEFAULT_ASK_USER_TIMEOUT_SECONDS",
    "DEFAULT_REAPER_INTERVAL_SECONDS",
    "ReaperJob",
    "ReaperJobReport",
]
