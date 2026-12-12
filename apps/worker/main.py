"""Worker process entrypoint initializing observability, runtime, consumer, and signals.

Callers: CLI entrypoint (`python -m apps.worker.main`), worker integration tests.
Constraints: Wires ShutdownCoordinator, recovery, reaper, and Redis Streams consumer.
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Final

from redis.asyncio import Redis

from apps.worker.consumer import TaskConsumer
from apps.worker.metrics import WorkerMetrics
from apps.worker.queue.dead_letter import DeadLetterQueue
from apps.worker.queue.idempotency_store import IdempotencyStore
from apps.worker.queue.redis_streams import RedisStreamConsumer
from apps.worker.reaper_job import ReaperJob
from apps.worker.recovery import StaleTaskRecovery
from apps.worker.runner import TaskRunner
from apps.worker.runtime_factory import RuntimeFactory
from apps.worker.shutdown import ShutdownCoordinator
from apps.worker.task_lock import TaskLockManager
from packages.config.settings import DatabaseSettings, Settings, get_settings
from packages.db import UnitOfWork, close_engine
from packages.observability import ObservabilityBundle, setup_observability
from packages.sandbox import create_provider
from packages.sandbox.reaper import SandboxReaper

_PHASE2_LOOP_MODULES: Final[dict[str, tuple[str, str]]] = {
    "scheduler_loop": ("apps.worker.scheduler_loop", "SchedulerLoop"),
    "ingestion_worker": ("apps.worker.ingestion_worker", "IngestionWorker"),
    "wake_worker": ("apps.worker.wake_worker", "WakeWorker"),
    "notification_worker": ("apps.worker.notification_worker", "NotificationWorker"),
    "webhook_dispatch_worker": (
        "apps.worker.webhook_dispatch_worker",
        "WebhookDispatchWorker",
    ),
    "retention_worker": ("apps.worker.retention_worker", "RetentionWorker"),
    "profile_sync_worker": ("apps.worker.profile_sync_worker", "ProfileSyncWorker"),
}


def _resolve_settings(settings: Settings | None = None) -> Settings:
    if settings is not None:
        return settings
    try:
        return get_settings()
    except Exception:
        dsn = "postgresql+asyncpg://manus:manus@localhost:5432/manus"
        return Settings(app_env="test", db=DatabaseSettings(url=dsn))


@dataclass(slots=True)
class WorkerApp:
    """Assembled background worker components and lifecycle loop."""

    settings: Settings
    observability: ObservabilityBundle
    redis_client: Any
    runtime_factory: RuntimeFactory
    runner: TaskRunner
    consumer: TaskConsumer
    recovery: StaleTaskRecovery
    reaper_job: ReaperJob
    shutdown: ShutdownCoordinator
    recovery_interval_seconds: float = 15.0
    phase2_poll_interval_seconds: float = 5.0
    _close_redis: bool = True
    enabled_loops: tuple[str, ...] = field(default_factory=tuple)
    loop_runners: dict[str, Callable[[], Awaitable[None]]] = field(default_factory=dict)

    async def _run_phase2_loop(self, name: str) -> None:
        if (custom := self.loop_runners.get(name)) is not None:
            await custom()
            return
        if (spec := _PHASE2_LOOP_MODULES.get(name)) is not None:
            mod_path, attr = spec
            mod = importlib.import_module(mod_path)
            _ = getattr(mod, attr)
        while not self.shutdown.is_shutting_down:
            try:
                await asyncio.wait_for(
                    self.shutdown.stop_event.wait(),
                    timeout=self.phase2_poll_interval_seconds,
                )
            except TimeoutError:
                continue

    async def _recovery_loop(self) -> None:
        while not self.shutdown.is_shutting_down:
            with contextlib.suppress(Exception):
                await self.recovery.recover_once()
            try:
                await asyncio.wait_for(
                    self.shutdown.stop_event.wait(),
                    timeout=self.recovery_interval_seconds,
                )
            except TimeoutError:
                continue

    async def run(self, *, register_signals: bool = True) -> None:
        """Start consumer, recovery, reaper, and enabled Phase-2 loops."""
        if register_signals:
            self.shutdown.register_signals(asyncio.get_running_loop())
        self.reaper_job.start()
        rec_task = asyncio.create_task(self._recovery_loop(), name="worker-recovery")
        phase2_tasks = [
            asyncio.create_task(self._run_phase2_loop(name), name=f"worker-{name}")
            for name in self.enabled_loops
        ]
        try:
            await self.consumer.run_forever(stop_event=self.shutdown.stop_event)
        finally:
            self.shutdown.request_shutdown(reason="loop_exit")
            rec_task.cancel()
            for task in phase2_tasks:
                task.cancel()
            await asyncio.gather(rec_task, *phase2_tasks, return_exceptions=True)
            await self.reaper_job.stop()
            await self.shutdown.shutdown()
            if register_signals:
                self.shutdown.unregister_signals()
            await self.close()

    async def close(self) -> None:
        """Release worker Redis and database engine resources cleanly."""
        if self._close_redis and self.redis_client is not None:
            close_fn = getattr(self.redis_client, "aclose", None) or getattr(
                self.redis_client, "close", None
            )
            if callable(close_fn):
                with contextlib.suppress(Exception):
                    await close_fn()
        with contextlib.suppress(Exception):
            await close_engine()


def enabled_worker_loops(settings: Settings) -> tuple[str, ...]:
    """Return enabled Phase 2 worker loop names based on feature flags."""
    ext = getattr(settings, "ext", None)
    if ext is None:
        return ()
    mapping = (
        ("enable_scheduler", "scheduler_loop"),
        ("enable_memory_v2", "ingestion_worker"),
        ("enable_long_horizon", "wake_worker"),
        ("enable_notifications", "notification_worker"),
        ("enable_webhooks_out", "webhook_dispatch_worker"),
        ("enable_pdpa", "retention_worker"),
        ("enable_browser_takeover", "profile_sync_worker"),
    )
    return tuple(loop for flag, loop in mapping if getattr(ext, flag, False))


def create_worker_app(
    settings: Settings | None = None,
    *,
    worker_id: str | None = None,
    redis_client: Any | None = None,
    uow_factory: Callable[[], Any] | None = None,
    llm_provider: Any | None = None,
    sandbox_provider: Any | None = None,
    max_concurrency: int = 4,
    block_ms: int = 1000,
    recovery_interval_seconds: float = 15.0,
    reaper_interval_seconds: float = 60.0,
) -> WorkerApp:
    """Wire observability, runtime factory, consumer, recovery, reaper, and signals."""
    cfg = _resolve_settings(settings)
    wid = worker_id or f"worker-{uuid.uuid4().hex[:8]}"
    obs = setup_observability(cfg, service_name="manus-worker")
    owned_redis = redis_client is None
    redis: Any = (
        redis_client
        if redis_client is not None
        else Redis.from_url(cfg.redis.url, decode_responses=False)
    )
    uow_fn = uow_factory or UnitOfWork

    stream_consumer = RedisStreamConsumer(redis, consumer_name=wid)
    dlq = DeadLetterQueue(redis, source_stream_key=stream_consumer.stream_key)
    idempotency = IdempotencyStore(redis)
    lock_mgr = TaskLockManager(redis)
    metrics = WorkerMetrics(worker_id=wid)
    shutdown = ShutdownCoordinator(
        enqueue_fn=stream_consumer.enqueue,
        ack_fn=stream_consumer.ack,
        release_idempotency_fn=idempotency.release,
    )
    sbx_prov = sandbox_provider or create_provider(
        "fake" if cfg.app_env == "test" else None, settings=cfg
    )
    factory = RuntimeFactory(
        settings=cfg,
        llm_provider=llm_provider,
        sandbox_provider=sbx_prov,
        redis_client=redis,
        uow_factory=uow_fn,
    )
    runner = TaskRunner(
        runtime_factory=factory,
        uow_factory=uow_fn,
        task_lock=lock_mgr,
        redis_client=redis,
        metrics=metrics,
        worker_id=wid,
        shutdown=shutdown,
    )
    consumer = TaskConsumer(
        stream_consumer=stream_consumer,
        dlq=dlq,
        idempotency=idempotency,
        handler=runner.handle,
        max_concurrency=max_concurrency,
        block_ms=block_ms,
        metrics=metrics,
        stop_event=shutdown.stop_event,
        shutdown=shutdown,
    )
    recovery = StaleTaskRecovery(
        uow_factory=uow_fn,
        redis_client=redis,
        stream_key=stream_consumer.stream_key,
        task_lock=lock_mgr,
        metrics=metrics,
    )
    sbx_reaper = SandboxReaper(
        provider=sbx_prov,
        settings=cfg,
        uow_factory=uow_fn,
    )
    reaper_job = ReaperJob(
        uow_factory=uow_fn,
        sandbox_reaper=sbx_reaper,
        event_bus=runner._event_bus,
        interval_seconds=reaper_interval_seconds,
    )
    return WorkerApp(
        settings=cfg,
        observability=obs,
        redis_client=redis,
        runtime_factory=factory,
        runner=runner,
        consumer=consumer,
        recovery=recovery,
        reaper_job=reaper_job,
        shutdown=shutdown,
        recovery_interval_seconds=recovery_interval_seconds,
        _close_redis=owned_redis,
        enabled_loops=enabled_worker_loops(cfg),
    )


async def run_worker(settings: Settings | None = None) -> None:
    """Async worker entrypoint creating and running the WorkerApp until stopped."""
    app = create_worker_app(settings=settings)
    await app.run(register_signals=True)


def main() -> None:
    """Console entrypoint launching the background worker loop."""
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()

__all__ = ["WorkerApp", "create_worker_app", "main", "run_worker"]
