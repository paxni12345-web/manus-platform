"""Unit tests for Rule #16 sensitive screen detection."""

from __future__ import annotations

import pytest

from packages.contracts.gui import GuiTakeoverTrigger
from packages.gui_agent.safety.sensitive_screen import (
    SensitiveScreenDetector,
    TakeoverRequested,
)


def test_login_screen_raises_takeover_requested() -> None:
    detector = SensitiveScreenDetector()
    with pytest.raises(TakeoverRequested) as exc_info:
        detector.assert_safe(
            "Sign in to your account\nEmail\nPassword",
            window_title="Account Login",
            url="https://auth.example.com/login",
        )
    assert exc_info.value.trigger == GuiTakeoverTrigger.login


def test_captcha_otp_and_payment_detection() -> None:
    detector = SensitiveScreenDetector()

    captcha = detector.inspect("Please complete the reCAPTCHA to verify you are human")
    assert captcha.detected is True
    assert captcha.trigger == GuiTakeoverTrigger.captcha

    otp = detector.inspect(
        "Enter the 6-digit verification code from your authenticator app"
    )
    assert otp.detected is True
    assert otp.trigger == GuiTakeoverTrigger.otp

    payment = detector.inspect("Checkout - Credit Card Number and CVV")
    assert payment.detected is True
    assert payment.trigger == GuiTakeoverTrigger.payment

    benign = detector.inspect("Welcome to LibreOffice Calc - Quarterly Report")
    assert benign.detected is False
    assert benign.trigger is None
