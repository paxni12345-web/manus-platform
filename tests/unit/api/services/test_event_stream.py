"""Unit tests for apps.api.services.event_stream DB catchup and Pub/Sub live merge.

Covers mid-task reconnection with Last-Event-ID, gapless deduplication between DB
history and Redis Pub/Sub, and bounded client queue overflow recovery.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Any

import pytest

from apps.api.services.event_stream import (
    EventStreamService,
    row_to_event,
    task_events_channel,
)
from packages.contracts.common import EventId, TaskId
from packages.contracts.events.agent import Thought, ThoughtEvent
from packages.contracts.events.lifecycle import (
    TaskDone,
    TaskDoneEvent,
    TaskStarted,
    TaskStartedEvent,
)
from packages.contracts.events.union import AnyEvent


def _make_event(seq: int, *, terminal: bool = False) -> AnyEvent:
    eid = EventId(f"01ARZ3NDEKTSV4RRFFQ69G5F{seq:02d}")
    tid = TaskId("01ARZ3NDEKTSV4RRFFQ69G5FTK")
    ts = datetime(2026, 11, 15, 7, 0, tzinfo=UTC)
    if seq == 1:
        return TaskStartedEvent(
            id=eid, task_id=tid, seq=1, ts=ts, payload=TaskStarted(mode="fast")
        )
    if terminal:
        return TaskDoneEvent(
            id=eid, task_id=tid, seq=seq, ts=ts, payload=TaskDone(summary="Finished")
        )
    return ThoughtEvent(
        id=eid, task_id=tid, seq=seq, ts=ts, payload=Thought(delta=f"step-{seq}")
    )


class _StubEventRepo:
    def __init__(self, events: list[AnyEvent]) -> None:
        self.events = list(events)

    async def list_since(
        self, task_id: str, since_seq: int = 0, limit: int = 200
    ) -> Sequence[Any]:
        _ = task_id
        return [e for e in self.events if e.seq > since_seq][:limit]


class _StubPubSub:
    def __init__(self, messages: list[dict[str, Any]]) -> None:
        self._messages = messages
        self.subscribed: list[str] = []
        self.closed = False

    async def subscribe(self, channel: str) -> None:
        self.subscribed.append(channel)

    async def unsubscribe(self, channel: str) -> None:
        _ = channel

    async def aclose(self) -> None:
        self.closed = True

    async def listen(self) -> AsyncIterator[dict[str, Any]]:
        for msg in self._messages:
            await asyncio.sleep(0)
            yield msg


class _StubRedis:
    def __init__(self, pubsub: _StubPubSub) -> None:
        self._pubsub = pubsub

    def pubsub(self, **_kwargs: Any) -> _StubPubSub:
        return self._pubsub


@pytest.mark.asyncio
async def test_event_stream_merges_db_catchup_and_live_pubsub_cleanly() -> None:
    ev1 = _make_event(1)
    ev2 = _make_event(2)
    ev3 = _make_event(3)
    ev4 = _make_event(4, terminal=True)

    # DB has events 1..2 initially; Pub/Sub delivers duplicate 2, then 3 and 4.
    repo = _StubEventRepo([ev1, ev2])
    pubsub = _StubPubSub(
        [
            {"type": "message", "data": ev2.model_dump_json().encode("utf-8")},
            {"type": "message", "data": ev3.model_dump_json()},
            {"type": "message", "data": ev4.model_dump_json()},
        ]
    )
    svc = EventStreamService(repo, _StubRedis(pubsub))
    tid = "01ARZ3NDEKTSV4RRFFQ69G5FTK"

    # Reconnect mid-task with last_event_id=1 -> receives [2, 3, 4] without dup 2.
    received = [
        ev
        async for ev in svc.stream_events(tid, last_event_id=1, stop_on_terminal=True)
    ]
    assert [e.seq for e in received] == [2, 3, 4]
    assert pubsub.subscribed == [task_events_channel(tid)]
    assert pubsub.closed is True


@pytest.mark.asyncio
async def test_slow_client_bounded_queue_overflow_recovers_missing_events_from_db() -> (
    None
):
    events = [_make_event(i, terminal=(i == 5)) for i in range(1, 6)]
    # Initially DB has only event 1; events 2..5 arrive while queue (size=2) overflows,
    # and are also persisted in DB so gap catchup recovers 2, 3, 4, 5 in order.
    repo = _StubEventRepo(events)
    initial_repo_view = _StubEventRepo([events[0]])
    pubsub = _StubPubSub(
        [{"type": "message", "data": e.model_dump_json()} for e in events[1:]]
    )
    svc = EventStreamService(initial_repo_view, _StubRedis(pubsub), client_queue_size=2)

    out: list[int] = []
    async for ev in svc.stream_events("01ARZ3NDEKTSV4RRFFQ69G5FTK"):
        out.append(ev.seq)
        if ev.seq == 1:
            # Simulate DB now having all events 1..5 while Pub/Sub overflowed.
            initial_repo_view.events = list(repo.events)
            await asyncio.sleep(0.01)

    assert out == [1, 2, 3, 4, 5]
    assert row_to_event(events[0].model_dump()).seq == 1
