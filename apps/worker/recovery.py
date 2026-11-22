"""Crash recovery sweeper detecting stale running tasks and enqueueing resume jobs.

Callers: apps.worker.main, periodic recovery loop, operator tooling/tests.
Constraints: Checks DB heartbeat cutoff + active TaskLockManager before re-enqueueing.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from apps.worker.metrics import WorkerMetrics
from apps.worker.queue.redis_streams import DEFAULT_STREAM_KEY, encode_envelope_fields
from apps.worker.task_lock import TaskLockManager
from packages.contracts.common import TaskId, utc_now
from packages.contracts.queue import QueueEnvelope, QueueMessageType

DEFAULT_STALE_HEARTBEAT_SECONDS: Final[float] = 30.0
DEFAULT_RECOVERY_DEDUP_PREFIX: Final[str] = "manus:recovery:dedup:"
DEFAULT_RECOVERY_DEDUP_TTL_SECONDS: Final[int] = 300
logger = logging.getLogger(__name__)

UowFactory = Callable[[], Any]


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _decode_str(val: Any) -> str:
    return val.decode("utf-8") if isinstance(val, bytes) else str(val)


@dataclass(slots=True)
class RecoveryReport:
    """Summary of one crash-recovery sweep across stale running tasks."""

    scanned: int = 0
    recovered_task_ids: list[str] = field(default_factory=list)
    skipped_locked_ids: list[str] = field(default_factory=list)
    skipped_dedup_ids: list[str] = field(default_factory=list)
    checkpoint_seqs: dict[str, int] = field(default_factory=dict)
    enqueued_stream_ids: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


class StaleTaskRecovery:
    """Finds running tasks with stale heartbeats and enqueues ``task.resume``."""

    def __init__(
        self,
        *,
        uow_factory: UowFactory,
        redis_client: Any,
        stream_key: str = DEFAULT_STREAM_KEY,
        task_lock: TaskLockManager | None = None,
        stale_after_seconds: float = DEFAULT_STALE_HEARTBEAT_SECONDS,
        dedup_prefix: str = DEFAULT_RECOVERY_DEDUP_PREFIX,
        dedup_ttl_seconds: int = DEFAULT_RECOVERY_DEDUP_TTL_SECONDS,
        clock: Callable[[], datetime] = utc_now,
        metrics: WorkerMetrics | None = None,
    ) -> None:
        if stale_after_seconds <= 0:
            raise ValueError("stale_after_seconds must be positive")
        self._uow_factory = uow_factory
        self._redis = redis_client
        self._stream_key = stream_key
        self._task_lock = task_lock
        self._stale_after_s = float(stale_after_seconds)
        self._dedup_prefix = dedup_prefix
        self._dedup_ttl_s = max(1, int(dedup_ttl_seconds))
        self._clock = clock
        self._metrics = metrics or WorkerMetrics()
        self._local_seen: set[str] = set()

    async def _claim_recovery_dedup(self, dedup_token: str) -> bool:
        if self._redis is not None and hasattr(self._redis, "set"):
            claimed = await self._redis.set(
                f"{self._dedup_prefix}{dedup_token}",
                "1",
                ex=self._dedup_ttl_s,
                nx=True,
            )
            return bool(claimed)
        if dedup_token in self._local_seen:
            return False
        self._local_seen.add(dedup_token)
        return True

    async def _release_recovery_dedup(self, dedup_token: str) -> None:
        if self._redis is not None and hasattr(self._redis, "delete"):
            await self._redis.delete(f"{self._dedup_prefix}{dedup_token}")
        self._local_seen.discard(dedup_token)

    async def recover_once(self, *, limit: int = 100) -> RecoveryReport:
        """Scan DB for stale running tasks and enqueue ``task.resume`` per stall."""
        now = _utc(self._clock())
        cutoff = now - timedelta(seconds=self._stale_after_s)
        report = RecoveryReport()

        async with self._uow_factory() as uow:
            stale_rows = await uow.tasks.find_stale_running(cutoff, limit=limit)
            checkpoints: dict[str, int] = {}
            for row in stale_rows:
                ckpt = await uow.checkpoints.load_latest(str(row.id))
                checkpoints[str(row.id)] = int(ckpt.step_seq) if ckpt is not None else 0

        report.scanned = len(stale_rows)
        for row in stale_rows:
            tid = str(row.id)
            if self._task_lock is not None:
                try:
                    if await self._task_lock.current_fencing_token(tid) is not None:
                        report.skipped_locked_ids.append(tid)
                        continue
                except Exception as exc:
                    report.errors.append(f"lock_check {tid}: {exc}")
                    continue

            raw_hb: datetime | None = getattr(
                row, "last_heartbeat_at", None
            ) or getattr(row, "created_at", None)
            hb_ref = _utc(raw_hb if raw_hb is not None else now)
            hb_epoch = int(hb_ref.timestamp())
            seq = checkpoints.get(tid, 0)
            dedup_token = f"{tid}:{hb_epoch}:{seq}"
            if not await self._claim_recovery_dedup(dedup_token):
                report.skipped_dedup_ids.append(tid)
                continue

            envelope = QueueEnvelope(
                message_type=QueueMessageType.task_resume,
                task_id=TaskId(tid),
                idempotency_key=f"task.recovery:{dedup_token}",
                attempt=1,
                trace_id=uuid.uuid4().hex,
                payload={
                    "reason": "heartbeat_timeout",
                    "checkpoint_seq": seq,
                    "stale_heartbeat_at": hb_ref.isoformat(),
                },
                enqueued_at=now,
            )
            try:
                raw_id = await self._redis.xadd(
                    self._stream_key, encode_envelope_fields(envelope)
                )
            except Exception as exc:
                await self._release_recovery_dedup(dedup_token)
                report.errors.append(f"enqueue {tid}: {exc}")
                continue

            report.recovered_task_ids.append(tid)
            report.checkpoint_seqs[tid] = seq
            report.enqueued_stream_ids[tid] = _decode_str(raw_id)
            self._metrics.record_resume()
            logger.info(
                "Recovered stale task %s at checkpoint_seq=%d (stream_id=%s)",
                tid,
                seq,
                report.enqueued_stream_ids[tid],
            )
        return report

    def check_resume_gate(
        self,
        *,
        sandbox_available: bool = True,
        snapshot_available: bool = True,
        connector_statuses: dict[str, bool] | None = None,
        required_connectors: list[str] | None = None,
    ) -> Any:
        """Evaluate E7 long-horizon resume policy before re-enqueuing a task."""
        from packages.agent_core.long_horizon.resume_policy import (
            evaluate_resume_policy,
        )

        return evaluate_resume_policy(
            sandbox_available=sandbox_available,
            snapshot_available=snapshot_available,
            connector_statuses=connector_statuses,
            required_connectors=required_connectors or (),
        )


__all__ = [
    "DEFAULT_RECOVERY_DEDUP_PREFIX",
    "DEFAULT_RECOVERY_DEDUP_TTL_SECONDS",
    "DEFAULT_STALE_HEARTBEAT_SECONDS",
    "RecoveryReport",
    "StaleTaskRecovery",
]
