"""Unit tests for GUI-to-E5 takeover bridge."""

from __future__ import annotations

import pytest

from packages.contracts.common import new_task_id
from packages.contracts.errors import AppError
from packages.contracts.gui import GuiSession, GuiSessionState, GuiTakeoverTrigger
from packages.contracts.takeover import TakeoverReason, TakeoverState
from packages.gui_agent.safety.takeover_bridge import TakeoverBridge


def test_takeover_handoff_and_release_lifecycle() -> None:
    bridge = TakeoverBridge(default_ttl_seconds=120)
    session = GuiSession(task_id=new_task_id(), state=GuiSessionState.running)

    paused_session, req = bridge.request_takeover(
        session, GuiTakeoverTrigger.otp, url="https://bank.example/2fa"
    )
    assert paused_session.state == GuiSessionState.takeover_active
    assert paused_session.takeover_reason == GuiTakeoverTrigger.otp
    assert req.reason == TakeoverReason.two_fa
    assert req.state == TakeoverState.requested

    active_req = bridge.activate_takeover(session.id)
    assert active_req.state == TakeoverState.active

    resumed_session, released_req = bridge.release_takeover(paused_session)
    assert resumed_session.state == GuiSessionState.running
    assert resumed_session.takeover_reason is None
    assert released_req.state == TakeoverState.released

    with pytest.raises(AppError):
        bridge.activate_takeover(session.id)
