"""Bounded-concurrency Redis Streams consumer with idempotency and DLQ routing.

Callers: apps.worker.main, worker consumer unit & integration tests.
Constraints: Deduplicates via IdempotencyStore; routes poison messages to DLQ.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Final

from apps.worker.metrics import WorkerMetrics
from apps.worker.queue.dead_letter import DeadLetterQueue
from apps.worker.queue.idempotency_store import IdempotencyStore
from apps.worker.queue.redis_streams import (
    DEFAULT_BLOCK_MS,
    DEFAULT_CLAIM_IDLE_MS,
    RedisStreamConsumer,
    StreamEntry,
)
from apps.worker.shutdown import ShutdownCoordinator, WorkerDrainInterrupt
from packages.contracts.queue import QueueEnvelope

DEFAULT_MAX_ATTEMPTS: Final[int] = 3
DEFAULT_MAX_CONCURRENCY: Final[int] = 4
logger = logging.getLogger(__name__)
EnvelopeHandler = Callable[[QueueEnvelope], Awaitable[Any]]


@dataclass(slots=True)
class ConsumeBatchResult:
    """Counters summarizing one ``consume_once`` poll/reclaim cycle."""

    fetched: int = 0
    processed: int = 0
    acked: int = 0
    deduplicated: int = 0
    retried: int = 0
    dead_lettered: int = 0
    errors: list[str] = field(default_factory=list)


class TaskConsumer:
    """Consumes task envelopes from Redis Streams with semaphore-bounded parallelism."""

    def __init__(
        self,
        *,
        stream_consumer: RedisStreamConsumer,
        dlq: DeadLetterQueue,
        idempotency: IdempotencyStore,
        handler: EnvelopeHandler,
        max_concurrency: int = DEFAULT_MAX_CONCURRENCY,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        claim_idle_ms: int = DEFAULT_CLAIM_IDLE_MS,
        block_ms: int = DEFAULT_BLOCK_MS,
        batch_size: int = 10,
        metrics: WorkerMetrics | None = None,
        stop_event: asyncio.Event | None = None,
        shutdown: ShutdownCoordinator | None = None,
    ) -> None:
        if max_concurrency < 1 or max_attempts < 1:
            raise ValueError("max_concurrency and max_attempts must be >= 1")
        self._stream, self._dlq, self._idempotency = stream_consumer, dlq, idempotency
        self._handler, self._max_attempts = handler, max_attempts
        self._claim_idle_ms = claim_idle_ms
        self._block_ms = max(0, int(block_ms))
        self._batch_size = max(1, int(batch_size))
        wid = stream_consumer.consumer_name
        self._metrics = metrics or WorkerMetrics(worker_id=wid)
        self._shutdown = shutdown
        self._stop_event = stop_event or (
            shutdown.stop_event if shutdown is not None else asyncio.Event()
        )
        self._sem = asyncio.Semaphore(max_concurrency)
        self._in_flight: dict[str, asyncio.Task[Any]] = {}
        self._failures: dict[str, int] = {}

    @property
    def active_count(self) -> int:
        """Number of currently executing stream entries."""
        return len(self._in_flight)

    def _failure_key(self, env: QueueEnvelope) -> str:
        return f"{env.task_id}:{env.message_type.value}:{env.idempotency_key}"

    async def _handle_failure(
        self, entry: StreamEntry, exc: Exception, res: ConsumeBatchResult
    ) -> None:
        env, fkey = entry.envelope, self._failure_key(entry.envelope)
        seen = max(env.attempt, self._failures.get(fkey, 0) + 1)
        self._failures[fkey] = seen
        retryable = getattr(exc, "retryable", True) is not False
        reason = str(exc) or type(exc).__name__
        code = str(getattr(exc, "code", "") or type(exc).__name__)
        await self._idempotency.release(env.idempotency_key)
        if not retryable or seen >= self._max_attempts:
            self._failures.pop(fkey, None)
            await self._dlq.send_to_dlq(
                env,
                original_message_id=entry.message_id,
                reason=reason,
                error_code=code,
                attempts=seen,
                consumer=self._stream.consumer_name,
                ack_group=self._stream.group_name,
            )
            res.dead_lettered += 1
            res.acked += 1
            logger.warning("Routed poison msg %s to DLQ: %s", entry.message_id, reason)
            return

        await self._stream.ack(entry.message_id)
        await self._stream.enqueue(env.model_copy(update={"attempt": seen + 1}))
        res.retried += 1
        res.acked += 1

    async def process_entry(
        self, entry: StreamEntry, *, result: ConsumeBatchResult | None = None
    ) -> None:
        """Execute one StreamEntry with idempotency deduplication and DLQ fallback."""
        res, env = result or ConsumeBatchResult(), entry.envelope
        tid = str(env.task_id)
        if not await self._idempotency.acquire(env.idempotency_key):
            await self._stream.ack(entry.message_id)
            if self._shutdown is not None:
                self._shutdown.mark_completed(tid)
            res.deduplicated += 1
            res.acked += 1
            return
        try:
            outcome = await self._handler(env)
        except WorkerDrainInterrupt:
            await self._idempotency.release(env.idempotency_key)
            return
        except Exception as exc:
            if self._shutdown is not None:
                self._shutdown.mark_completed(tid)
            res.errors.append(f"{tid}: {exc}")
            await self._handle_failure(entry, exc, res)
            return
        if getattr(outcome, "reason", None) == "worker_shutdown":
            await self._idempotency.release(env.idempotency_key)
            return
        self._failures.pop(self._failure_key(env), None)
        await self._idempotency.mark_completed(env.idempotency_key, result_ref=tid)
        await self._stream.ack(entry.message_id)
        if self._shutdown is not None:
            self._shutdown.mark_completed(tid)
        res.processed += 1
        res.acked += 1

    async def _run_bounded(
        self, entry: StreamEntry, res: ConsumeBatchResult, lock: asyncio.Lock
    ) -> None:
        async with lock, self._sem:
            if self._stop_event.is_set():
                return
            await self.process_entry(entry, result=res)

    async def _fetch(self, *, count: int, reclaim_stale: bool) -> list[StreamEntry]:
        entries: list[StreamEntry] = []
        if reclaim_stale and self._claim_idle_ms >= 0:
            _nxt, claimed = await self._stream.claim_stale(
                min_idle_ms=self._claim_idle_ms, count=count
            )
            entries.extend(claimed)
        rem = count - len(entries)
        if rem > 0 and not self._stop_event.is_set():
            block = 0 if entries else self._block_ms
            entries.extend(await self._stream.read(count=rem, block_ms=block))
        return entries

    async def consume_once(
        self, *, count: int | None = None, reclaim_stale: bool = True
    ) -> ConsumeBatchResult:
        """Fetch one bounded batch and wait for all spawned tasks in the batch."""
        res = ConsumeBatchResult()
        if self._stop_event.is_set():
            return res
        cnt = min(self._batch_size, count or self._batch_size)
        entries = await self._fetch(count=cnt, reclaim_stale=reclaim_stale)
        res.fetched = len(entries)
        if not entries:
            return res
        pending = await self._stream.pending_count()
        q_at = entries[0].envelope.enqueued_at
        self._metrics.record_queue_lag(enqueued_at=q_at, pending_count=pending)
        tasks: list[asyncio.Task[None]] = []
        task_locks: dict[str, asyncio.Lock] = {}
        for entry in entries:
            lock = task_locks.setdefault(str(entry.envelope.task_id), asyncio.Lock())
            task = asyncio.create_task(self._run_bounded(entry, res, lock))
            self._in_flight[entry.message_id] = task
            if self._shutdown is not None:
                self._shutdown.register_task(
                    str(entry.envelope.task_id),
                    entry.envelope,
                    async_task=task,
                    stream_message_id=entry.message_id,
                )

            def _on_done(_t: asyncio.Task[Any], mid: str = entry.message_id) -> None:
                self._in_flight.pop(mid, None)

            task.add_done_callback(_on_done)
            tasks.append(task)
        await asyncio.gather(*tasks)
        return res

    async def run_until_idle(
        self, *, max_cycles: int = 50, reclaim_stale: bool = True
    ) -> ConsumeBatchResult:
        """Drain queued messages (including retries) up to ``max_cycles``."""
        await self._stream.ensure_group()
        total = ConsumeBatchResult()
        for _ in range(max_cycles):
            if self._stop_event.is_set():
                break
            b = await self.consume_once(reclaim_stale=reclaim_stale)
            for k in ("fetched", "processed", "acked", "deduplicated", "retried"):
                setattr(total, k, getattr(total, k) + getattr(b, k))
            total.dead_lettered += b.dead_lettered
            total.errors.extend(b.errors)
            if b.fetched == 0 and b.retried == 0:
                break
        return total

    async def run_forever(self, *, stop_event: asyncio.Event | None = None) -> None:
        """Continuously consume stream entries until stop signal is set."""
        stopper = stop_event or self._stop_event
        await self._stream.ensure_group()
        while not stopper.is_set() and not self._stop_event.is_set():
            try:
                batch = await self.consume_once()
                if batch.fetched == 0 and not stopper.is_set():
                    await asyncio.sleep(0.01)
            except asyncio.CancelledError:
                break
        await self.drain()

    async def drain(self) -> None:
        """Wait for any currently running tasks to complete before exit."""
        tasks = [t for t in self._in_flight.values() if not t.done()]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
