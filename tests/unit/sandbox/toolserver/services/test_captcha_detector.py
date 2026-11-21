"""Unit tests for packages/sandbox/toolserver/services/captcha_detector.py."""

from __future__ import annotations

from packages.contracts.takeover import TakeoverReason
from packages.sandbox.toolserver.services.captcha_detector import detect_human_gate


def test_captcha_detector_identifies_gates_without_false_positives() -> None:
    """Detects captcha, 2FA, and login gates while passing normal pages."""
    c = detect_human_gate(html='<div class="g-recaptcha"></div>')
    assert c.detected is True and c.reason == TakeoverReason.captcha

    t = detect_human_gate(title="Two-Factor Authentication", html="Enter OTP code")
    assert t.detected is True and t.reason == TakeoverReason.two_fa

    lg = detect_human_gate(
        url="https://app.example/login", html="<input type='password'>"
    )
    assert lg.detected is True and lg.reason == TakeoverReason.login

    ok = detect_human_gate(
        url="https://docs.example/guide", title="Docs", html="<p>Hello</p>"
    )
    assert ok.detected is False
