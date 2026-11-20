"""Unit tests for packages/agent_core/event_emitter.py.

Covers: Sequential per-task seq ordering under concurrency, durable EventEmitterPort
append + ordered Redis Pub/Sub dispatch, secret scrubbing, and DB failure errors.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Self

import pytest

from packages.agent_core.event_emitter import (
    EventEmitError,
    EventEmitter,
    EventRepoPort,
    EventUowPort,
    InMemoryEventRepo,
    RedisPublishPort,
    event_channel,
)
from packages.config.secrets import REDACTED_MASK
from packages.contracts.common import TaskId, new_task_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.union import parse_event


class _RecordingRedis:
    def __init__(self, *, fail: bool = False) -> None:
        self.published: list[tuple[str, str | bytes]] = []
        self.fail = fail

    async def publish(self, channel: str, message: str | bytes) -> int:
        if self.fail:
            raise ConnectionError("redis down")
        self.published.append((channel, message))
        return 1


class _FailingEventRepo:
    async def append(
        self,
        *,
        task_id: str,
        event_type: EventType | str,
        payload: dict[str, Any],
        event_id: str | None = None,
        created_at: datetime | None = None,
    ) -> Any:
        _ = (task_id, event_type, payload, event_id, created_at)
        raise OSError("db connection lost")


class _FakeEventUow:
    def __init__(self, repo: EventRepoPort) -> None:
        self._repo = repo
        self.entered = 0

    async def __aenter__(self) -> Self:
        self.entered += 1
        return self

    async def __aexit__(self, *_exc: object) -> None:
        return None

    @property
    def events(self) -> EventRepoPort:
        return self._repo


async def test_concurrent_emit_preserves_monotonic_seq_and_publish_order() -> None:
    """Concurrent emits for the same task yield contiguous seq=1..N in Redis order."""
    repo = InMemoryEventRepo()
    redis = _RecordingRedis()
    assert isinstance(repo, EventRepoPort)
    assert isinstance(redis, RedisPublishPort)

    emitter = EventEmitter(event_repo=repo, redis_client=redis)
    t1, t2 = new_task_id(), new_task_id()

    await asyncio.gather(
        *[
            emitter.emit(t1, EventType.thought, {"delta": f"chunk-{i}"})
            for i in range(6)
        ],
        emitter.emit(
            t2, EventType.task_started, {"mode": "fast", "prompt_preview": "p"}
        ),
    )

    t1_seqs = [int(r.seq) for r in repo.events if r.task_id == str(t1)]
    assert t1_seqs == [1, 2, 3, 4, 5, 6]
    t2_seqs = [int(r.seq) for r in repo.events if r.task_id == str(t2)]
    assert t2_seqs == [1]

    t1_frames = [
        parse_event(msg) for ch, msg in redis.published if ch == event_channel(t1)
    ]
    assert [ev.seq for ev in t1_frames] == [1, 2, 3, 4, 5, 6]
    assert emitter.published_count == 7


async def test_db_failure_raises_explicit_error_without_publishing() -> None:
    """EventEmitError wraps DB errors cleanly without phantom Redis publishes."""
    redis = _RecordingRedis()
    emitter = EventEmitter(event_repo=_FailingEventRepo(), redis_client=redis)
    tid = new_task_id()

    with pytest.raises(EventEmitError) as exc_info:
        await emitter.emit(
            tid, EventType.task_started, {"mode": "fast", "prompt_preview": "hi"}
        )

    err = exc_info.value
    assert err.code == ErrorCode.INTERNAL_ERROR
    assert err.details == {"task_id": str(tid), "event_type": "task_started"}
    assert redis.published == []
    assert emitter.published_count == 0


async def test_uow_scrubbing_background_queue_and_redis_fault_tolerance() -> None:
    """Emitter supports UoW, scrubs secrets, drains queue, and survives Redis down."""
    repo = InMemoryEventRepo()
    uow = _FakeEventUow(repo)
    assert isinstance(uow, EventUowPort)

    def uow_factory() -> EventUowPort:
        return uow

    redis_ok = _RecordingRedis()
    bg = EventEmitter(
        uow_factory=uow_factory, redis_client=redis_ok, background_publish=True
    )
    tid: TaskId = new_task_id()
    ev = await bg.emit_event(
        tid,
        EventType.terminal_output,
        {"session_id": "s1", "chunk": "ok", "api_key": "sk-secret-value"},
    )
    await bg.flush()
    await bg.close()

    assert uow.entered == 1
    assert repo.events[0].payload["api_key"] == REDACTED_MASK
    assert parse_event(redis_ok.published[0][1]).seq == ev.seq

    bad_redis = _RecordingRedis(fail=True)
    resilient = EventEmitter(event_repo=repo, redis_client=bad_redis)
    persisted = await resilient.emit_event(
        tid,
        EventType.task_done,
        {"summary": "done", "deliverables": [], "assumptions": []},
    )
    assert persisted.seq == 2
    assert resilient.failed_publish_count == 1
