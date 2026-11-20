"""Human-in-the-loop interaction and approval gate event payloads.

Callers: ask_user/approval_gate, API messages router, events/union.py, and UI.
Constraints: AskUser with empty options must allow free text input.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from packages.contracts.common import ApprovalId, MessageId, UserId, UtcDateTime
from packages.contracts.events.base import BaseEvent, EventType
from packages.contracts.tool import RiskLevel


class AskUser(BaseModel):
    """Payload emitted when the agent pauses to ask the user a clarifying question."""

    question: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list)
    allow_free_text: bool = True

    @model_validator(mode="after")
    def _validate_free_text_when_no_options(self) -> AskUser:
        if not self.options and not self.allow_free_text:
            raise ValueError("AskUser with empty options must set allow_free_text=True")
        return self

    @property
    def is_free_text_only(self) -> bool:
        """Return True when no preset options exist and only free text is accepted."""
        return len(self.options) == 0 and self.allow_free_text


class UserMessage(BaseModel):
    """Payload recording an injected user message or response during a task."""

    message_id: MessageId | None = None
    content: str = Field(min_length=1)


class ApprovalRequested(BaseModel):
    """Payload emitted when a high-risk action requires explicit user approval."""

    approval_id: ApprovalId
    action: str = Field(min_length=1)
    risk: RiskLevel
    expires_at: UtcDateTime


class ApprovalResolved(BaseModel):
    """Payload emitted once a pending approval request is approved or denied."""

    approval_id: ApprovalId
    approved: bool
    resolved_by: UserId


class AskUserEvent(BaseEvent):
    """Interaction event prompting the user for input."""

    type: Literal[EventType.ask_user] = EventType.ask_user
    payload: AskUser


class UserMessageEvent(BaseEvent):
    """Interaction event recording a user message submitted to a task."""

    type: Literal[EventType.user_message] = EventType.user_message
    payload: UserMessage


class ApprovalRequestedEvent(BaseEvent):
    """Interaction event pausing execution pending user approval."""

    type: Literal[EventType.approval_requested] = EventType.approval_requested
    payload: ApprovalRequested


class ApprovalResolvedEvent(BaseEvent):
    """Interaction event recording the outcome of an approval request."""

    type: Literal[EventType.approval_resolved] = EventType.approval_resolved
    payload: ApprovalResolved


__all__ = [
    "ApprovalRequested",
    "ApprovalRequestedEvent",
    "ApprovalResolved",
    "ApprovalResolvedEvent",
    "AskUser",
    "AskUserEvent",
    "UserMessage",
    "UserMessageEvent",
]
