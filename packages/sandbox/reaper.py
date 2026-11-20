"""Background sandbox TTL and orphan reaper for idle stop, hard expiry, and sweep.

Callers: Worker periodic background maintenance and sandbox lifecycle tests.
Constraints: Reuses lifecycle.evaluate_expiration; snapshots before idle stop.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.config import Settings, get_settings
from packages.config.limits import SANDBOX_HARD_TTL_SECONDS, SANDBOX_IDLE_TTL_SECONDS
from packages.contracts.common import utc_now
from packages.contracts.sandbox import SandboxInfo, SandboxStatus
from packages.db.models.sandbox import SandboxModel
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.observability import get_logger
from packages.sandbox.lifecycle import evaluate_expiration
from packages.sandbox.manager import SandboxLeaseStore, _row_to_info
from packages.sandbox.providers.base import SandboxProvider, SandboxProviderError

_logger = get_logger(__name__)

SnapshotCallback = Callable[[SandboxInfo], Awaitable[str | None] | str | None]
KnownIdsCallback = Callable[[], Awaitable[set[str]] | set[str]]
_UowFactory = Callable[[], AbstractAsyncContextManager[Any]]


class ReaperReport(BaseModel):
    """Structured summary of actions taken during one reaper sweep pass."""

    model_config = ConfigDict(frozen=True)

    idle_stopped: list[str] = Field(default_factory=list)
    hard_deleted: list[str] = Field(default_factory=list)
    orphans_deleted: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


async def _maybe_await(value: Any) -> Any:
    if asyncio.isfuture(value) or hasattr(value, "__await__"):
        return await value
    return value


class SandboxReaper:
    """Sweeps idle, hard-expired, and orphan sandboxes across DB and provider."""

    def __init__(
        self,
        *,
        provider: SandboxProvider,
        settings: Settings | None = None,
        lease_store: SandboxLeaseStore | None = None,
        uow_factory: _UowFactory | None = None,
        snapshot_fn: SnapshotCallback | None = None,
        known_ids_fn: KnownIdsCallback | None = None,
        clock: Callable[[], datetime] = utc_now,
        idle_ttl_seconds: int | None = None,
        hard_ttl_seconds: int | None = None,
        orphan_grace_seconds: float = 0.0,
        interval_s: float = 30.0,
    ) -> None:
        cfg = (settings or get_settings()).sandbox
        self._provider = provider
        self._store, self._uow_factory = lease_store, uow_factory
        self._snapshot_fn, self._known_ids_fn = snapshot_fn, known_ids_fn
        self._clock = clock
        self._idle_ttl_s = (
            idle_ttl_seconds or cfg.idle_ttl_seconds or SANDBOX_IDLE_TTL_SECONDS
        )
        self._hard_ttl_s = (
            hard_ttl_seconds or cfg.hard_ttl_seconds or SANDBOX_HARD_TTL_SECONDS
        )
        self._orphan_grace_s = max(0.0, float(orphan_grace_seconds))
        self._interval_s = max(0.1, float(interval_s))
        self._io_lock = asyncio.Lock()
        self._loop_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    async def _run_db(self, fn: Callable[[Any], Awaitable[Any]]) -> Any:
        if self._uow_factory is not None:
            async with AsyncExitStack() as stack:
                uow = await stack.enter_async_context(self._uow_factory())
                return await fn(uow.sandboxes)
        if self._store is not None:
            async with self._io_lock:
                return await fn(self._store)
        return None

    async def _fetch_live_rows(self) -> list[tuple[SandboxInfo, datetime]]:
        async def _query(repo: SandboxRepository) -> list[tuple[SandboxInfo, datetime]]:
            sess: AsyncSession | None = getattr(repo, "session", None)
            if sess is None:
                return []
            stmt = select(SandboxModel).where(
                SandboxModel.status != SandboxStatus.deleted.value
            )
            rows = (await sess.scalars(stmt)).all()
            return [
                (_row_to_info(r), _utc(r.last_activity_at or r.created_at))
                for r in rows
            ]

        return list(await self._run_db(_query) or [])

    async def _expire_hard(
        self, sid: str, in_prov: bool, deleted: list[str], errors: list[str]
    ) -> None:
        if in_prov:
            try:
                await self._provider.delete(sid)
            except SandboxProviderError as exc:
                errors.append(f"delete {sid}: {exc}")
                return
        await self._run_db(
            lambda r: r.set_status(sid, SandboxStatus.deleted, touch_activity=True)
        )
        deleted.append(sid)

    async def _stop_idle(
        self, info: SandboxInfo, in_prov: bool, stopped: list[str], errors: list[str]
    ) -> None:
        sid = str(info.id)
        snap_key: str | None = None
        if self._snapshot_fn is not None:
            try:
                snap_key = await _maybe_await(self._snapshot_fn(info))
            except Exception as exc:
                errors.append(f"snapshot {sid}: {exc}")
                return
        if in_prov:
            try:
                await self._provider.stop(sid)
            except SandboxProviderError as exc:
                errors.append(f"stop {sid}: {exc}")
                return

        async def _persist(repo: SandboxRepository) -> None:
            if snap_key:
                await repo.attach_snapshot(sid, snap_key)
            await repo.set_status(sid, SandboxStatus.stopped, touch_activity=False)

        await self._run_db(_persist)
        stopped.append(sid)

    async def run_once(self) -> ReaperReport:
        """Execute one full TTL and orphan sweep pass and return a summary report."""
        now = _utc(self._clock())
        provider_map = {str(s.id): s for s in await self._provider.list()}
        has_db = self._uow_factory is not None or self._store is not None
        live = await self._fetch_live_rows() if has_db else []
        idle_stopped: list[str] = []
        hard_deleted: list[str] = []
        orphans_deleted: list[str] = []
        errors: list[str] = []

        candidates = (
            live if has_db else [(s, _utc(s.created_at)) for s in provider_map.values()]
        )
        for info, last_active in candidates:
            expired, reason = evaluate_expiration(
                info,
                last_active_at=last_active,
                idle_ttl_s=self._idle_ttl_s,
                hard_ttl_s=self._hard_ttl_s,
                now=now,
            )
            if not expired:
                continue
            sid = str(info.id)
            in_prov = sid in provider_map
            if reason in {"expires_at", "hard_ttl"}:
                await self._expire_hard(sid, in_prov, hard_deleted, errors)
            elif reason == "idle_ttl":
                await self._stop_idle(info, in_prov, idle_stopped, errors)

        known: set[str] | None = (
            set(await _maybe_await(self._known_ids_fn()))
            if self._known_ids_fn is not None
            else ({str(i.id) for i, _ in live} if has_db else None)
        )
        if known is not None:
            for sid, p_info in provider_map.items():
                if sid in known:
                    continue
                age_s = (now - _utc(p_info.created_at)).total_seconds()
                if self._orphan_grace_s > 0.0 and age_s < self._orphan_grace_s:
                    continue
                try:
                    await self._provider.delete(sid)
                    orphans_deleted.append(sid)
                except SandboxProviderError as exc:
                    errors.append(f"orphan_delete {sid}: {exc}")

        if idle_stopped or hard_deleted or orphans_deleted:
            _logger.info(
                "sandbox_reaper.sweep",
                idle_stopped=len(idle_stopped),
                hard_deleted=len(hard_deleted),
                orphans_deleted=len(orphans_deleted),
            )
        return ReaperReport(
            idle_stopped=idle_stopped,
            hard_deleted=hard_deleted,
            orphans_deleted=orphans_deleted,
            errors=errors,
        )

    def start(self) -> asyncio.Task[None]:
        """Start periodic background reaper loop."""
        if self._loop_task is None or self._loop_task.done():
            self._stop_event.clear()
            self._loop_task = asyncio.create_task(self._loop())
        return self._loop_task

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            await self.run_once()
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._interval_s
                )
            except TimeoutError:
                continue

    async def stop(self) -> None:
        """Stop background reaper loop cleanly."""
        self._stop_event.set()
        if self._loop_task is not None:
            self._loop_task.cancel()
            await asyncio.gather(self._loop_task, return_exceptions=True)
            self._loop_task = None


__all__ = ["KnownIdsCallback", "ReaperReport", "SandboxReaper", "SnapshotCallback"]
