"""Unit tests for packages/sandbox/toolserver/services/takeover_state.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.errors import AppError
from packages.contracts.takeover import TakeoverReason, TakeoverState
from packages.sandbox.toolserver.services.takeover_state import TakeoverStateMachine


def test_takeover_state_transitions_and_expiry() -> None:
    """Enforces requested->active->released and expires after TTL."""
    now = [datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)]
    sm = TakeoverStateMachine(_now=lambda: now[0])

    with pytest.raises(AppError):
        sm.activate()

    sm.request_takeover(
        task_id="t1", reason=TakeoverReason.captcha, url="https://x.test", timeout_s=60
    )
    assert sm.state == TakeoverState.requested
    sm.activate()
    assert bool(sm.is_active) is True
    sm.release()
    assert str(sm.state) == TakeoverState.released.value

    with pytest.raises(AppError):
        sm.activate()

    sm2 = TakeoverStateMachine(_now=lambda: now[0])
    sm2.request_takeover(
        task_id="t2", reason="login", url="https://x.test", timeout_s=30
    )
    now[0] = now[0] + timedelta(seconds=31)
    assert sm2.check_expiry() is True
    assert sm2.state == TakeoverState.expired
