"""Unit tests for packages/agent_core/safety/policy_engine.py."""

from __future__ import annotations

import pytest

from packages.agent_core.safety.policy_engine import PolicyEngine
from packages.contracts.common import TaskId, new_task_id
from packages.contracts.events.base import EventType
from packages.contracts.org import OrgPolicy
from packages.contracts.tool import RiskLevel


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[EventType, dict[str, object]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, object]
    ) -> None:
        self.events.append((event_type, payload))


@pytest.mark.asyncio
async def test_policy_engine_blocks_denied_tool_and_emits_policy_denied() -> None:
    policy = OrgPolicy(
        allowed_tools=["file_read", "shell_exec"],
        denied_tools=["shell_exec"],
        require_approval_for=["high"],
    )
    emitter = _FakeEmitter()
    engine = PolicyEngine(policy, task_id=new_task_id(), emitter=emitter)

    d_denied = await engine.authorize_tool("shell_exec", risk_level=RiskLevel.high)
    assert d_denied.allowed is False
    assert len(emitter.events) == 1
    assert emitter.events[0][0] == EventType.policy_denied

    d_ok = await engine.authorize_tool("file_read", risk_level=RiskLevel.low)
    assert d_ok.allowed is True
