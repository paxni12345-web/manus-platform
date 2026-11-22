"""Unit tests for browser_ext2.handoff_triggers."""

from __future__ import annotations

import pytest

from packages.sandbox.toolserver.browser_ext2.handoff_triggers import (
    HandoffCategory,
    detect_handoff_trigger,
)


@pytest.mark.parametrize(
    ("html", "expected_cat"),
    [
        (
            '<div class="g-recaptcha">Verify you are human</div>',
            HandoffCategory.CAPTCHA,
        ),
        (
            '<form><input type="password" name="pw" /><button>Sign In</button></form>',
            HandoffCategory.LOGIN,
        ),
        (
            "<div>Enter your 6-digit OTP verification code</div>",
            HandoffCategory.OTP_2FA,
        ),
        (
            '<div><input name="cvv" /><button>Agree &amp; Buy</button></div>',
            HandoffCategory.PAYMENT,
        ),
        (
            "<div>Please accept Terms of Service to continue</div>",
            HandoffCategory.LEGAL_TOS,
        ),
    ],
)
def test_all_fakesite_gates_stop_and_request_takeover(
    html: str, expected_cat: HandoffCategory
) -> None:
    decision = detect_handoff_trigger(html, url="https://fakesite.local/gate")
    assert decision.requires_handoff is True
    assert decision.category == expected_cat
    assert decision.reason


def test_normal_content_does_not_trigger_handoff() -> None:
    decision = detect_handoff_trigger("<html><body><h1>Catalog</h1></body></html>")
    assert decision.requires_handoff is False
    assert decision.category is None
