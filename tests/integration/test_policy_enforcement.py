"""Integration test: PolicyEngine enforces OrgPolicy and emits PolicyDenied."""

from __future__ import annotations

import pytest

from packages.agent_core.safety.policy_engine import PolicyEngine
from packages.contracts.common import JsonDict, TaskId, new_task_id
from packages.contracts.events.base import EventType
from packages.contracts.org import OrgPolicy


class _RecordingEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


@pytest.mark.integration
async def test_policy_engine_blocks_denied_tool_and_emits_event() -> None:
    emitter = _RecordingEmitter()
    policy = OrgPolicy(allowed_tools=["web_search"], denied_tools=["shell_exec"])
    tid = new_task_id()
    engine = PolicyEngine(policy, task_id=tid, emitter=emitter)

    allow_decision = await engine.authorize_tool("web_search")
    assert allow_decision.allowed is True

    deny_decision = await engine.authorize_tool("shell_exec")
    assert deny_decision.allowed is False
    assert len(emitter.events) == 1
    assert emitter.events[0][1] == EventType.policy_denied
