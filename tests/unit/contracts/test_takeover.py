"""Unit tests for TakeoverRequest, TakeoverState transitions, and InputEvent.

Target: packages/contracts/takeover.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.takeover import (
    InputEvent,
    TakeoverReason,
    TakeoverRequest,
    TakeoverState,
    validate_takeover_transition,
)


def test_takeover_state_transitions() -> None:
    """Takeover transitions allow requested->active->released and reject invalid."""
    req = TakeoverRequest(
        task_id=new_task_id(),
        reason=TakeoverReason.captcha,
        url="https://example.com/login",
        expires_at=utc_now(),
    )
    assert req.state == TakeoverState.requested
    assert (
        validate_takeover_transition(TakeoverState.requested, TakeoverState.active)
        == TakeoverState.active
    )
    assert (
        validate_takeover_transition(TakeoverState.active, TakeoverState.released)
        == TakeoverState.released
    )

    with pytest.raises(AppError) as exc_info:
        validate_takeover_transition(TakeoverState.released, TakeoverState.active)
    assert exc_info.value.code == ErrorCode.TAKEOVER_CONFLICT


def test_input_event_bounds_on_coords_text_and_rate() -> None:
    """InputEvent enforces screen coordinate bounds, text <= 1024, and rate <= 60."""
    ev = InputEvent(kind="mouse_click", x=640, y=360, seq=1, rate_per_sec=10)
    assert ev.x == 640

    with pytest.raises(ValidationError):
        InputEvent(kind="text_input", text="a" * 1025)

    with pytest.raises(ValidationError):
        InputEvent(kind="mouse_move", x=8000, y=100)

    with pytest.raises(ValidationError):
        InputEvent(kind="key_press", key="Enter", rate_per_sec=61)
