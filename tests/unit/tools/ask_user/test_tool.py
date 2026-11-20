"""Unit tests for packages/tools/ask_user/tool.py (waiting, resume, 24h timeout)."""

from __future__ import annotations

import pytest

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskStatus
from packages.tools.ask_user import ASK_USER_MAX_WAIT_SECONDS, AskUserTool
from packages.tools.base import ToolContext


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


@pytest.mark.asyncio
async def test_ask_user_sets_waiting_user_and_resumes_when_answered() -> None:
    """Emits ask_user with PauseSignal when pausing, then resumes on user_reply."""
    emitter = _FakeEmitter()
    tool = AskUserTool()
    args = tool.validate_args(
        {
            "question": "Which region should we deploy to?",
            "options": ["ap-southeast-1", "us-east-1"],
            "allow_free_text": False,
        }
    )
    ctx = ToolContext(task_id="t_ask1", event_emitter=emitter)

    paused = await tool.run(args, ctx)
    assert paused.ok is True
    assert paused.pause_signal is not None
    assert paused.pause_signal.reason == "ask_user"
    assert paused.pause_signal.options == ["ap-southeast-1", "us-east-1"]
    assert ctx.extra["task_status"] == TaskStatus.waiting_user.value
    assert len(emitter.events) == 1
    assert emitter.events[0][1] == EventType.ask_user

    ctx.extra["user_reply"] = "ap-southeast-1"
    resumed = await tool.run(args, ctx)
    assert resumed.ok is True
    assert resumed.pause_signal is None
    assert isinstance(resumed.output, dict)
    assert resumed.output["resumed"] is True
    assert resumed.output["answer"] == "ap-southeast-1"
    assert ctx.extra["task_status"] == TaskStatus.running.value


@pytest.mark.asyncio
async def test_ask_user_cancels_politely_after_24_hours_unanswered() -> None:
    """Cancels task politely and emits task_cancelled when unanswered for >= 24h."""
    emitter = _FakeEmitter()
    tool = AskUserTool()
    args = tool.validate_args({"question": "Please provide API credentials."})
    ctx = ToolContext(
        task_id="t_ask2",
        event_emitter=emitter,
        extra={"waited_seconds": ASK_USER_MAX_WAIT_SECONDS},
    )

    res = await tool.run(args, ctx)
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.TOOL_TIMEOUT
    assert "24 hours" in res.error.message
    assert ctx.extra["task_status"] == TaskStatus.cancelled.value
    assert emitter.events[0][1] == EventType.task_cancelled
