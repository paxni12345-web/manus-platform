"""Unit tests for packages/agent_core/integration/connector_flow.py."""

from __future__ import annotations

import pytest

from packages.agent_core.integration.connector_flow import (
    handle_connector_auth_required,
    resume_after_connector_auth,
)
from packages.contracts.common import TaskId, new_task_id
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskStatus


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[EventType, dict[str, object]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, object]
    ) -> None:
        self.events.append((event_type, payload))


@pytest.mark.asyncio
async def test_connector_flow_pauses_and_resumes_after_auth() -> None:
    emitter = _FakeEmitter()
    paused = await handle_connector_auth_required(
        task_id=new_task_id(),
        connector_id="gmail",
        auth_url="https://auth.example.com/gmail",
        emitter=emitter,
    )
    assert paused.status == TaskStatus.waiting_user
    assert emitter.events[0][0] == EventType.connector_auth_required

    connected = {"gmail": True}

    async def check_conn(cid: str) -> bool:
        return connected.get(cid, False)

    resumed = await resume_after_connector_auth(
        connector_id="gmail", is_connected=check_conn
    )
    assert resumed.resumed is True
    assert resumed.status == TaskStatus.running
