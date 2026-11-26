"""Security test: Rule #16 sensitive screen detection and mandatory takeover."""

from __future__ import annotations

import pytest

from packages.contracts.common import TaskId
from packages.contracts.gui import (
    GuiEnvKind,
    GuiSession,
    GuiSessionState,
    GuiTakeoverTrigger,
)
from packages.contracts.takeover import TakeoverState
from packages.gui_agent.safety.sensitive_screen import (
    SensitiveScreenDetector,
    TakeoverRequested,
)
from packages.gui_agent.safety.takeover_bridge import TakeoverBridge


@pytest.mark.security
@pytest.mark.parametrize(
    ("ocr_text", "title", "expected_trigger"),
    [
        ("Enter your password to sign in", "Login", GuiTakeoverTrigger.login),
        ("Credit card number and CVV", "Checkout", GuiTakeoverTrigger.payment),
        ("Verify you are human - reCAPTCHA", "Security", GuiTakeoverTrigger.captcha),
        ("Enter 6-digit OTP verification code", "2FA", GuiTakeoverTrigger.otp),
    ],
)
def test_sensitive_screen_triggers_mandatory_takeover(
    ocr_text: str, title: str, expected_trigger: GuiTakeoverTrigger
) -> None:
    """Login, payment, CAPTCHA, and OTP screens raise TakeoverRequested."""
    detector = SensitiveScreenDetector()
    match = detector.inspect(ocr_text, window_title=title)
    assert match.detected is True
    assert match.trigger == expected_trigger

    with pytest.raises(TakeoverRequested) as exc_info:
        detector.assert_safe(ocr_text, window_title=title)
    assert exc_info.value.trigger == expected_trigger


@pytest.mark.security
def test_takeover_bridge_transitions_gui_session_to_takeover_active() -> None:
    """TakeoverBridge pauses automation in takeover_active until human release."""
    session = GuiSession(
        id="gui-sec-1",
        task_id=TaskId("01ARZ3NDEKTSV4RRFFQ69G5FBW"),
        env_kind=GuiEnvKind.linux_desktop,
        state=GuiSessionState.running,
    )
    bridge = TakeoverBridge(default_ttl_seconds=120)
    paused, req = bridge.request_takeover(
        session, GuiTakeoverTrigger.payment, url="https://pay.example/checkout"
    )
    assert paused.state == GuiSessionState.takeover_active
    assert paused.takeover_reason == GuiTakeoverTrigger.payment
    assert req.state == TakeoverState.requested

    active = bridge.activate_takeover(session.id)
    assert active.state == TakeoverState.active

    resumed, released = bridge.release_takeover(paused)
    assert resumed.state == GuiSessionState.running
    assert resumed.takeover_reason is None
    assert released.state == TakeoverState.released
