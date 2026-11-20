"""Unit tests for apps.worker.event_bus Redis Pub/Sub event and cancel channels.

Verifies ordered event delivery to subscribers on task:{task_id}:events, task_id
mismatch validation on publish_raw_event, and cancel signals on task:{task_id}:cancel.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import fakeredis.aioredis
import pytest

from apps.worker.event_bus import (
    WorkerEventBus,
    task_cancel_channel,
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


@pytest.mark.asyncio
async def test_worker_event_bus_delivers_events_in_order_and_cancel_signals() -> None:
    redis: Any = fakeredis.aioredis.FakeRedis()
    bus = WorkerEventBus(redis)
    tid = TaskId("01ARZ3NDEKTSV4RRFFQ69G5FTB")
    ts = datetime(2026, 11, 15, 7, 0, tzinfo=UTC)

    assert task_events_channel(tid) == f"task:{tid}:events"
    assert task_cancel_channel(tid) == f"task:{tid}:cancel"

    ev1 = TaskStartedEvent(
        id=EventId("01ARZ3NDEKTSV4RRFFQ69G5FE1"),
        task_id=tid,
        seq=1,
        ts=ts,
        payload=TaskStarted(mode="fast"),
    )
    ev2 = ThoughtEvent(
        id=EventId("01ARZ3NDEKTSV4RRFFQ69G5FE2"),
        task_id=tid,
        seq=2,
        ts=ts,
        payload=Thought(delta="thinking"),
    )
    ev3 = TaskDoneEvent(
        id=EventId("01ARZ3NDEKTSV4RRFFQ69G5FE3"),
        task_id=tid,
        seq=3,
        ts=ts,
        payload=TaskDone(summary="complete"),
    )

    received_seqs: list[int] = []
    sub_ready = asyncio.Event()

    async def _consume_events() -> None:
        sub_iter = bus.subscribe_events(tid).__aiter__()
        sub_ready.set()
        for _ in range(3):
            ev = await sub_iter.__anext__()
            received_seqs.append(ev.seq)
        await sub_iter.aclose()  # type: ignore[attr-defined]

    consumer_task = asyncio.create_task(_consume_events())
    await sub_ready.wait()
    await asyncio.sleep(0.01)

    await bus.publish_event(ev1)
    await bus.publish_raw_event(tid, ev2.model_dump(mode="json"))
    await bus.publish_event(ev3)
    await asyncio.wait_for(consumer_task, timeout=2.0)
    assert received_seqs == [1, 2, 3]

    # Cancel channel roundtrip.
    cancel_ready = asyncio.Event()
    cancel_msgs: list[dict[str, object]] = []

    async def _consume_cancel() -> None:
        c_iter = bus.subscribe_cancel(tid).__aiter__()
        cancel_ready.set()
        msg = await c_iter.__anext__()
        cancel_msgs.append(msg)
        await c_iter.aclose()  # type: ignore[attr-defined]

    cancel_task = asyncio.create_task(_consume_cancel())
    await cancel_ready.wait()
    await asyncio.sleep(0.01)
    await bus.publish_cancel(tid, reason="budget_exceeded", requested_by="user-1")
    await asyncio.wait_for(cancel_task, timeout=2.0)
    assert cancel_msgs[0]["task_id"] == str(tid)
    assert cancel_msgs[0]["reason"] == "budget_exceeded"
    assert cancel_msgs[0]["requested_by"] == "user-1"

    # Mismatched task_id and empty task_id are rejected.
    with pytest.raises(ValueError, match="does not match"):
        await bus.publish_raw_event(
            "01ARZ3NDEKTSV4RRFFQ69G5FXX", ev1.model_dump(mode="json")
        )
    with pytest.raises(ValueError, match="not be empty"):
        task_events_channel("   ")
    await redis.aclose()
