"""Warm sandbox pool maintaining pre-provisioned ready sandboxes with atomic claims.

Callers: SandboxManager, worker warm-pool daemon, and pool unit tests.
Constraints: Bounded to [min_size, max_size] (2-5); serializes single-session DB I/O.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.config import Settings, get_settings
from packages.config.limits import (
    SANDBOX_HARD_TTL_SECONDS,
    SANDBOX_WARM_POOL_MAX,
    SANDBOX_WARM_POOL_MIN,
)
from packages.contracts.common import TaskId, new_ulid, utc_now
from packages.contracts.sandbox import SandboxInfo, SandboxSpec, SandboxStatus
from packages.db.models.sandbox import SandboxModel
from packages.db.repositories.sandbox_repo import SandboxRepository
from packages.observability import get_logger, record_sandbox_create
from packages.sandbox.manager import SandboxLeaseStore, _row_to_info
from packages.sandbox.network_policy import validate_network_policy
from packages.sandbox.providers import create_provider
from packages.sandbox.providers.base import SandboxProvider
from packages.sandbox.resource_limits import resolve_resource_limits

_logger = get_logger(__name__)
_UowFactory = Callable[[], AbstractAsyncContextManager[Any]]


class WarmPoolConfig(BaseModel):
    """Configuration bounds and replenishment interval for WarmPoolManager."""

    model_config = ConfigDict(frozen=True)

    min_size: int = Field(default=SANDBOX_WARM_POOL_MIN, ge=0)
    max_size: int = Field(default=SANDBOX_WARM_POOL_MAX, ge=1)
    provider: str | None = None
    ttl_seconds: int = Field(default=SANDBOX_HARD_TTL_SECONDS, gt=0)
    replenish_interval_s: float = Field(default=5.0, gt=0.0)

    @model_validator(mode="after")
    def _validate_bounds(self) -> WarmPoolConfig:
        if self.min_size > self.max_size:
            raise ValueError("min_size must be <= max_size")
        return self


class WarmPoolManager:
    """Maintains ready warm-pool sandboxes and serves atomic task claims."""

    def __init__(
        self,
        *,
        provider: SandboxProvider | None = None,
        settings: Settings | None = None,
        config: WarmPoolConfig | None = None,
        lease_store: SandboxLeaseStore | None = None,
        uow_factory: _UowFactory | None = None,
        spec: SandboxSpec | None = None,
        auto_replenish: bool = True,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        cfg = settings or get_settings()
        self._provider = provider or create_provider(settings=cfg)
        self._config = config or WarmPoolConfig(
            ttl_seconds=cfg.sandbox.hard_ttl_seconds
        )
        self._store, self._uow_factory = lease_store, uow_factory
        raw = spec or SandboxSpec(image=cfg.sandbox.docker_image)
        lim = resolve_resource_limits(raw.limits)
        self._spec = raw.model_copy(
            update={"limits": lim, "network": validate_network_policy(raw.network)}
        )
        self._auto_replenish, self._clock = auto_replenish, clock
        self._warm: dict[str, SandboxInfo] = {}
        self._io_lock, self._replenish_lock = asyncio.Lock(), asyncio.Lock()
        self._bg_tasks: set[asyncio.Task[Any]] = set()
        self._loop_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    @property
    def _in_memory(self) -> bool:
        return self._uow_factory is None and self._store is None

    async def _run_db(self, fn: Callable[[Any], Any]) -> Any:
        if self._uow_factory is not None:
            async with AsyncExitStack() as stack:
                uow = await stack.enter_async_context(self._uow_factory())
                return await fn(uow.sandboxes)
        if self._store is not None:
            async with self._io_lock:
                return await fn(self._store)
        return None

    async def warm_count(self) -> int:
        """Return count of currently unclaimed ready sandboxes in the warm pool."""
        if self._in_memory:
            async with self._io_lock:
                return len(self._warm)

        async def _count(repo: Any) -> int:
            sess: AsyncSession | None = getattr(repo, "session", None)
            if sess is None:
                return len(self._warm)
            now = self._clock()
            conds = [
                SandboxModel.task_id.is_(None),
                SandboxModel.status == SandboxStatus.ready.value,
                SandboxModel.expires_at.is_(None) | (SandboxModel.expires_at > now),
            ]
            if self._config.provider:
                conds.append(SandboxModel.provider == self._config.provider)
            val = await sess.scalar(select(func.count(SandboxModel.id)).where(*conds))
            return int(val or 0)

        return int(await self._run_db(_count) or 0)

    async def ensure_warm(self, *, target: int | None = None) -> list[SandboxInfo]:
        """Provision sandboxes up to min(target or min_size, max_size) cleanly."""
        async with self._replenish_lock:
            cap = self._config.max_size
            goal = self._config.min_size if target is None else min(max(0, target), cap)
            deficit = max(0, min(goal, cap) - await self.warm_count())
            created = [await self._provision_warm_one() for _ in range(deficit)]
            if created:
                _logger.info("warm_pool.replenished", added=len(created))
            return created

    async def _provision_warm_one(self) -> SandboxInfo:
        t0 = time.perf_counter()
        info = await self._provider.create(f"warm-{new_ulid()[:12]}", self._spec)
        record_sandbox_create(time.perf_counter() - t0)
        exp = info.expires_at or (
            self._clock().astimezone(UTC) + timedelta(seconds=self._config.ttl_seconds)
        )
        upd = {"status": SandboxStatus.ready, "expires_at": exp, "task_id": TaskId("")}
        warm = info.model_copy(update=upd)
        if self._in_memory:
            async with self._io_lock:
                self._warm[str(warm.id)] = warm
            return warm
        kw = dict(
            sandbox_id=str(warm.id),
            task_id=None,
            provider=warm.provider,
            external_id=warm.external_id,
            status=SandboxStatus.ready,
            endpoint=warm.endpoint,
            expires_at=exp,
        )
        await self._run_db(lambda r: r.create(**kw))
        return warm

    async def claim(self, task_id: str) -> SandboxInfo | None:
        """Atomically claim one warm sandbox for task_id, or return None if empty."""
        if not task_id.strip():
            raise ValueError("task_id must be non-empty")
        if self._in_memory:
            async with self._io_lock:
                if not self._warm:
                    return None
                sid = next(iter(self._warm))
                claimed: SandboxInfo | None = self._warm.pop(sid).model_copy(
                    update={"task_id": TaskId(task_id), "status": SandboxStatus.busy}
                )
        else:

            async def _db_claim(repo: SandboxRepository) -> SandboxInfo | None:
                row = await repo.claim_warm(task_id, provider=self._config.provider)
                return _row_to_info(row) if row is not None else None

            claimed = await self._run_db(_db_claim)
        if claimed is not None and self._auto_replenish:
            task = asyncio.create_task(self.ensure_warm())
            self._bg_tasks.add(task)
            task.add_done_callback(self._bg_tasks.discard)
        return claimed

    async def wait_replenish(self) -> None:
        """Await any scheduled background replenish tasks."""
        if self._bg_tasks:
            await asyncio.gather(*tuple(self._bg_tasks))

    async def drain(self) -> int:
        """Delete all idle unassigned sandboxes currently held in the warm pool."""
        if self._in_memory:
            async with self._io_lock:
                ids = list(self._warm)
                self._warm.clear()
            for sid in ids:
                await self._provider.delete(sid)
            return len(ids)

        async def _pop_db_ids(repo: SandboxRepository) -> list[str]:
            sess = repo.session
            stmt = select(SandboxModel.id).where(
                SandboxModel.task_id.is_(None),
                SandboxModel.status == SandboxStatus.ready.value,
            )
            ids = [str(r) for r in (await sess.scalars(stmt)).all()]
            for sid in ids:
                await repo.set_status(sid, SandboxStatus.deleted)
            return ids

        ids = list(await self._run_db(_pop_db_ids) or [])
        for sid in ids:
            await self._provider.delete(sid)
        return len(ids)

    def start_background(self) -> asyncio.Task[None]:
        """Start periodic warm-pool replenishment loop if not already running."""
        if self._loop_task is None or self._loop_task.done():
            self._stop_event.clear()
            self._loop_task = asyncio.create_task(self._replenish_loop())
        return self._loop_task

    async def _replenish_loop(self) -> None:
        while not self._stop_event.is_set():
            await self.ensure_warm()
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._config.replenish_interval_s
                )
            except TimeoutError:
                continue

    async def aclose(self) -> None:
        """Stop periodic replenishment loop and cancel pending background tasks."""
        self._stop_event.set()
        pending = [t for t in (self._loop_task, *self._bg_tasks) if t is not None]
        for t in pending:
            t.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        self._loop_task = None
        self._bg_tasks.clear()


__all__ = ["WarmPoolConfig", "WarmPoolManager"]
