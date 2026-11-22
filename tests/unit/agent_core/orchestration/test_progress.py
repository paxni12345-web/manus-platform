"""Unit tests for packages/agent_core/orchestration/progress.py."""

from __future__ import annotations

import pytest

from packages.agent_core.orchestration.progress import ThrottledProgressEmitter
from packages.contracts.common import TaskId, new_task_id
from packages.contracts.events.base import EventType


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[EventType, dict[str, object]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, object]
    ) -> None:
        self.events.append((event_type, payload))


@pytest.mark.asyncio
async def test_progress_emitter_throttles_frequent_updates() -> None:
    now = [0.0]
    fake = _FakeEmitter()
    tracker = ThrottledProgressEmitter(
        task_id=new_task_id(),
        emitter=fake,
        min_interval_s=1.0,
        clock=lambda: now[0],
    )
    assert await tracker.maybe_emit(done=1, total=5) is True
    now[0] = 0.2
    assert await tracker.maybe_emit(done=2, total=5) is False
    now[0] = 1.1
    assert await tracker.maybe_emit(done=3, total=5) is True
    now[0] = 1.2
    # Final item always emits immediately.
    assert await tracker.maybe_emit(done=5, total=5) is True
    assert tracker.emitted_count == 3
