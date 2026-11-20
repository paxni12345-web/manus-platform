"""Unit tests for apps.api.sse wire frame encoding and keepalive heartbeat streaming.

Verifies canonical `id: <seq>\\nevent: <type>\\ndata: <json>\\n\\n` SSE framing, retry
directives, comment sanitization, and periodic keepalive pings during idle intervals.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest

from apps.api.sse import (
    HEARTBEAT_FRAME,
    encode_heartbeat,
    encode_retry_directive,
    encode_sse_event,
    encode_sse_frame,
    with_keepalive,
)
from packages.contracts.common import EventId, TaskId
from packages.contracts.events.base import BaseEvent
from packages.contracts.events.lifecycle import TaskStarted, TaskStartedEvent


def _sample_event(seq: int = 1) -> TaskStartedEvent:
    return TaskStartedEvent(
        id=EventId("01ARZ3NDEKTSV4RRFFQ69G5FEV"),
        task_id=TaskId("01ARZ3NDEKTSV4RRFFQ69G5FTK"),
        seq=seq,
        ts=datetime(2026, 11, 15, 7, 0, tzinfo=UTC),
        payload=TaskStarted(mode="fast", prompt_preview="Build hello world"),
    )


def test_encode_sse_event_and_frame_follow_canonical_spec() -> None:
    ev = _sample_event(seq=7)
    frame = encode_sse_event(ev)
    assert frame.startswith("id: 7\nevent: task_started\ndata: {")
    assert frame.endswith("}\n\n")

    custom = encode_sse_frame(
        data="line1\nline2",
        event="custom_ev",
        event_id=42,
        retry_ms=2500,
    )
    assert (
        custom == "retry: 2500\nid: 42\nevent: custom_ev\ndata: line1\ndata: line2\n\n"
    )
    assert encode_retry_directive(1500) == "retry: 1500\n\n"
    assert encode_heartbeat("ping\r\nnow") == ": ping  now\n\n"

    with pytest.raises(ValueError, match="non-negative"):
        encode_retry_directive(-1)
    with pytest.raises(ValueError, match="non-negative"):
        encode_sse_frame(data="x", retry_ms=-5)


@pytest.mark.asyncio
async def test_with_keepalive_injects_heartbeats_and_formats_events() -> None:
    async def _slow_source() -> AsyncIterator[BaseEvent | str]:
        yield _sample_event(seq=1)
        await asyncio.sleep(0.06)
        yield _sample_event(seq=2)

    frames: list[str] = [
        frame
        async for frame in with_keepalive(
            _slow_source(),
            keepalive_seconds=0.02,
            retry_ms=1000,
            emit_initial_retry=True,
        )
    ]
    assert frames[0] == "retry: 1000\n\n"
    assert frames[1].startswith("id: 1\nevent: task_started\n")
    assert HEARTBEAT_FRAME in frames
    assert frames[-1].startswith("id: 2\nevent: task_started\n")

    with pytest.raises(ValueError, match="positive"):
        async for _ in with_keepalive(_slow_source(), keepalive_seconds=0):
            pass
