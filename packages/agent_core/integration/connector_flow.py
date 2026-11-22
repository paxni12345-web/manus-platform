"""Connector auth pause/resume flow for ConnectorAuthRequired errors.

Callers: agent_core/loop.py, agent_core/tool_dispatcher.py.
Constraints: Emits EventType.connector_auth_required, pauses task, resumes on auth.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from packages.contracts.common import TaskId
from packages.contracts.events.base import EventType
from packages.contracts.events.ext import ConnectorAuthRequired
from packages.contracts.task import TaskStatus
from packages.contracts.tool import EventEmitterPort


class ConnectorAuthError(RuntimeError):
    """Raised when a connector tool lacks valid user OAuth credentials."""

    def __init__(self, connector_id: str, *, auth_url: str | None = None) -> None:
        super().__init__(f"Connector {connector_id!r} requires user authorization.")
        self.connector_id = connector_id
        self.auth_url = auth_url


@dataclass(slots=True)
class ConnectorFlowOutcome:
    """Outcome of handling a ConnectorAuthError or resuming after auth."""

    status: TaskStatus
    connector_id: str
    auth_url: str | None = None
    resumed: bool = False


async def handle_connector_auth_required(
    *,
    task_id: TaskId,
    connector_id: str,
    auth_url: str | None = None,
    emitter: EventEmitterPort | None = None,
) -> ConnectorFlowOutcome:
    """Emit connector_auth_required and pause task in waiting_user state."""
    if emitter is not None:
        payload = ConnectorAuthRequired(
            connector_id=connector_id, url=auth_url
        ).model_dump(mode="json")
        await emitter.emit(task_id, EventType.connector_auth_required, payload)

    return ConnectorFlowOutcome(
        status=TaskStatus.waiting_user,
        connector_id=connector_id,
        auth_url=auth_url,
        resumed=False,
    )


async def resume_after_connector_auth(
    *,
    connector_id: str,
    is_connected: Callable[[str], Awaitable[bool]],
) -> ConnectorFlowOutcome:
    """Verify connector is now authorized and return running status."""
    ok = await is_connected(connector_id)
    if not ok:
        return ConnectorFlowOutcome(
            status=TaskStatus.waiting_user,
            connector_id=connector_id,
            resumed=False,
        )
    return ConnectorFlowOutcome(
        status=TaskStatus.running,
        connector_id=connector_id,
        resumed=True,
    )
