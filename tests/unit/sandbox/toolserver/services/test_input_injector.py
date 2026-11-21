"""Unit tests for packages/sandbox/toolserver/services/input_injector.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError
from packages.contracts.takeover import InputEvent
from packages.sandbox.toolserver.services.input_injector import InputInjector
from packages.sandbox.toolserver.services.takeover_state import TakeoverStateMachine


async def test_input_injector_requires_active_takeover_and_rate_limits() -> None:
    """Rejects events when not active and drops events exceeding rate cap."""
    sm = TakeoverStateMachine()
    clk = [100.0]
    inj = InputInjector(takeover=sm, max_events_per_sec=2, _clock=lambda: clk[0])
    ev = InputEvent(kind="mouse_click", x=10, y=20, seq=1)

    with pytest.raises(AppError):
        await inj.inject(ev)

    sm.request_takeover(task_id="t1", reason="manual", url="https://x.test")
    with pytest.raises(AppError):
        await inj.inject(ev)

    sm.activate()
    assert await inj.inject(ev) is True
    assert await inj.inject(ev) is True
    assert await inj.inject(ev) is False
    assert inj.dropped_count == 1
