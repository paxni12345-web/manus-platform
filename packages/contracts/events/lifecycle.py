"""Task lifecycle event payloads and typed BaseEvent envelopes.

Callers: EventEmitter, SSE event stream, events/union.py, and CLI/Web reducers.
Constraints: BudgetWarning.pct is restricted to 80 or 95; payloads stay immutable.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from packages.contracts.common import Money
from packages.contracts.errors import ErrorDetail
from packages.contracts.events.base import BaseEvent, EventType
from packages.contracts.files import FileRef


class TaskStarted(BaseModel):
    """Payload emitted when a worker begins executing a task."""

    mode: str = "fast"
    prompt_preview: str = ""


class TaskDone(BaseModel):
    """Payload emitted upon successful task completion with verified deliverables."""

    summary: str
    deliverables: list[FileRef] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class TaskFailed(BaseModel):
    """Payload emitted when a task terminates due to an unrecoverable error."""

    error: ErrorDetail


class TaskCancelled(BaseModel):
    """Payload emitted when a task stops following cooperative cancellation."""

    reason: str = "user_requested"


class BudgetWarning(BaseModel):
    """Payload emitted at 80% and 95% Cost Guard utilization thresholds."""

    pct: Literal[80, 95]
    spent_usd: Money
    limit_usd: Money


class ErrorEventPayload(BaseModel):
    """Payload emitted for a non-fatal or transient error during task execution."""

    error: ErrorDetail


class TaskStartedEvent(BaseEvent):
    """Lifecycle event emitted when a task transitions to running."""

    type: Literal[EventType.task_started] = EventType.task_started
    payload: TaskStarted


class TaskDoneEvent(BaseEvent):
    """Lifecycle event emitted when a task finishes successfully."""

    type: Literal[EventType.task_done] = EventType.task_done
    payload: TaskDone


class TaskFailedEvent(BaseEvent):
    """Lifecycle event emitted when a task terminates with an error."""

    type: Literal[EventType.task_failed] = EventType.task_failed
    payload: TaskFailed


class TaskCancelledEvent(BaseEvent):
    """Lifecycle event emitted when a task is cancelled."""

    type: Literal[EventType.task_cancelled] = EventType.task_cancelled
    payload: TaskCancelled


class BudgetWarningEvent(BaseEvent):
    """Lifecycle event emitted when spending crosses a warning threshold."""

    type: Literal[EventType.budget_warning] = EventType.budget_warning
    payload: BudgetWarning


class ErrorEvent(BaseEvent):
    """Lifecycle event carrying a structured non-fatal error notice."""

    type: Literal[EventType.error] = EventType.error
    payload: ErrorEventPayload


__all__ = [
    "BudgetWarning",
    "BudgetWarningEvent",
    "ErrorEvent",
    "ErrorEventPayload",
    "TaskCancelled",
    "TaskCancelledEvent",
    "TaskDone",
    "TaskDoneEvent",
    "TaskFailed",
    "TaskFailedEvent",
    "TaskStarted",
    "TaskStartedEvent",
]
