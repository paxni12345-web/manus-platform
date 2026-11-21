"""Live browser takeover request, state machine, and bounded input event contracts.

Callers: sandbox/toolserver, db takeover_repo, API takeover WS/REST, and agent_core.
Constraints: InputEvent enforces coordinate bounds, text <= 1024 chars, and rate cap.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, Literal

from pydantic import BaseModel, Field

from packages.contracts.common import TaskId, UtcDateTime
from packages.contracts.errors import AppError, ErrorCode


class TakeoverReason(StrEnum):
    """Why the agent paused and requested human browser takeover."""

    captcha = "captcha"
    login = "login"
    two_fa = "2fa"
    manual = "manual"


class TakeoverState(StrEnum):
    """Lifecycle state of a browser takeover session."""

    requested = "requested"
    active = "active"
    released = "released"
    expired = "expired"


ALLOWED_TAKEOVER_TRANSITIONS: Final[dict[TakeoverState, frozenset[TakeoverState]]] = {
    TakeoverState.requested: frozenset(
        {TakeoverState.active, TakeoverState.released, TakeoverState.expired}
    ),
    TakeoverState.active: frozenset({TakeoverState.released, TakeoverState.expired}),
    TakeoverState.released: frozenset(),
    TakeoverState.expired: frozenset(),
}


def validate_takeover_transition(
    current: TakeoverState, target: TakeoverState
) -> TakeoverState:
    """Validate takeover state transition or raise AppError(TAKEOVER_CONFLICT)."""
    if target not in ALLOWED_TAKEOVER_TRANSITIONS[current]:
        raise AppError(
            ErrorCode.TAKEOVER_CONFLICT,
            f"Illegal takeover transition from {current.value!r} to {target.value!r}",
            details={"from": current.value, "to": target.value},
        )
    return target


class TakeoverRequest(BaseModel):
    """Request to hand browser control over to a human operator."""

    task_id: TaskId
    reason: TakeoverReason
    url: str = Field(min_length=1, max_length=2048)
    expires_at: UtcDateTime
    state: TakeoverState = TakeoverState.requested


class InputEvent(BaseModel):
    """Bounded mouse or keyboard event forwarded during active browser takeover."""

    kind: Literal[
        "mouse_move", "mouse_click", "mouse_scroll", "key_press", "text_input"
    ]
    x: int | None = Field(default=None, ge=0, le=7680)
    y: int | None = Field(default=None, ge=0, le=4320)
    key: str | None = Field(default=None, min_length=1, max_length=32)
    text: str | None = Field(default=None, max_length=1024)
    seq: int = Field(default=0, ge=0)
    rate_per_sec: int = Field(default=1, ge=1, le=60)


__all__ = [
    "ALLOWED_TAKEOVER_TRANSITIONS",
    "InputEvent",
    "TakeoverReason",
    "TakeoverRequest",
    "TakeoverState",
    "validate_takeover_transition",
]
