"""Discriminated union of all 19 canonical task events and parse_event helper.

Callers: API event replay/SSE, CLI render, worker event bus, and tests.
Constraints: Unrecognized or missing event types must raise UnknownEventError.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Annotated, Any, TypeAlias

from pydantic import Field, TypeAdapter

from packages.contracts.events.agent import (
    PlanUpdatedEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    ThoughtEvent,
)
from packages.contracts.events.base import UnknownEventError, extract_event_type
from packages.contracts.events.ext import (
    ConnectorAuthRequiredEvent,
    MemoryRecalledEvent,
    PolicyDeniedEvent,
    ScheduleFiredEvent,
    SkillLoadedEvent,
    TakeoverActiveEvent,
    TakeoverReleasedEvent,
    TakeoverRequestedEvent,
    WideResearchProgressEvent,
)
from packages.contracts.events.interaction import (
    ApprovalRequestedEvent,
    ApprovalResolvedEvent,
    AskUserEvent,
    UserMessageEvent,
)
from packages.contracts.events.lifecycle import (
    BudgetWarningEvent,
    ErrorEvent,
    TaskCancelledEvent,
    TaskDoneEvent,
    TaskFailedEvent,
    TaskStartedEvent,
)
from packages.contracts.events.tools import (
    BrowserFrameEvent,
    FileCreatedEvent,
    TerminalOutputEvent,
    ToolCallEvent,
    ToolResultEvent,
)

AnyEvent: TypeAlias = Annotated[
    TaskStartedEvent
    | TaskDoneEvent
    | TaskFailedEvent
    | TaskCancelledEvent
    | BudgetWarningEvent
    | ErrorEvent
    | ThoughtEvent
    | PlanUpdatedEvent
    | SubagentStartedEvent
    | SubagentFinishedEvent
    | ToolCallEvent
    | ToolResultEvent
    | TerminalOutputEvent
    | BrowserFrameEvent
    | FileCreatedEvent
    | AskUserEvent
    | UserMessageEvent
    | ApprovalRequestedEvent
    | ApprovalResolvedEvent
    | ConnectorAuthRequiredEvent
    | SkillLoadedEvent
    | MemoryRecalledEvent
    | ScheduleFiredEvent
    | TakeoverRequestedEvent
    | TakeoverActiveEvent
    | TakeoverReleasedEvent
    | WideResearchProgressEvent
    | PolicyDeniedEvent,
    Field(discriminator="type"),
]

_EVENT_ADAPTER: TypeAdapter[AnyEvent] = TypeAdapter(AnyEvent)


def parse_event(data: Mapping[str, Any] | str | bytes) -> AnyEvent:
    """Parse a JSON string/bytes or dict into a typed AnyEvent via its 'type' field."""
    raw: Any = json.loads(data) if isinstance(data, str | bytes) else data
    if not isinstance(raw, Mapping):
        raise UnknownEventError(None)
    extract_event_type(raw)
    return _EVENT_ADAPTER.validate_python(raw)


__all__ = ["AnyEvent", "UnknownEventError", "parse_event"]
