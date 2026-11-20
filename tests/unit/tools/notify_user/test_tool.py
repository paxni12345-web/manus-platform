"""Unit tests for packages/tools/notify_user/tool.py (event emit, 1/min coalescing)."""

from __future__ import annotations

import pytest

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.events.base import EventType
from packages.tools.base import ToolContext
from packages.tools.notify_user import NotifyUserTool


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


class _FakeNotificationSink:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, list[str]]] = []

    async def notify(self, task_id: str, message: str, attachments: list[str]) -> None:
        self.sent.append((task_id, message, attachments))


@pytest.mark.asyncio
async def test_notify_user_emits_event_and_coalesces_frequent_calls() -> None:
    """Emits first update immediately, coalesces calls <60s, and flushes after 60s."""
    now = 100.0
    emitter = _FakeEmitter()
    sink = _FakeNotificationSink()
    tool = NotifyUserTool(clock=lambda: now, sink=sink)
    ctx = ToolContext(task_id="t_notify1", event_emitter=emitter)

    first = await tool.run(
        tool.validate_args(
            {"message": "Downloaded dataset", "attachments": ["data/raw.csv"]}
        ),
        ctx,
    )
    assert first.ok is True
    assert isinstance(first.output, dict)
    assert first.output["delivered"] is True
    assert first.output["coalesced"] is False
    assert len(emitter.events) == 1
    assert len(sink.sent) == 1

    now = 120.0
    second = await tool.run(
        tool.validate_args({"message": "Cleaned missing rows"}), ctx
    )
    assert second.ok is True
    assert isinstance(second.output, dict)
    assert second.output["delivered"] is False
    assert second.output["coalesced"] is True
    assert len(emitter.events) == 1

    now = 165.0
    third = await tool.run(
        tool.validate_args(
            {"message": "Generated chart", "attachments": ["charts/out.png"]}
        ),
        ctx,
    )
    assert third.ok is True
    assert isinstance(third.output, dict)
    assert third.output["delivered"] is True
    assert third.output["coalesced"] is True
    assert third.output["merged_count"] == 2
    assert "Cleaned missing rows\nGenerated chart" == third.output["message"]
    assert third.output["attachments"] == ["charts/out.png"]
    assert len(emitter.events) == 2
    assert len(sink.sent) == 2
