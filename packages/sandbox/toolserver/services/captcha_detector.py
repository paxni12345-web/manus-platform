"""Detect CAPTCHA, login, and 2FA gates to trigger request_takeover (never bypass).

Callers: browser_controller, toolserver browser router, and unit tests.
Constraints: Pure Python + stdlib; zero bypass logic; <120 LOC.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.contracts.takeover import TakeoverReason

_CAPTCHA_RE = re.compile(
    r"(g-recaptcha|h-captcha|cf-turnstile|challenges\.cloudflare\.com|"
    r"verify you are human|are you a robot|i'?m not a robot|arkoselabs|funcaptcha)",
    re.IGNORECASE,
)
_TWO_FA_RE = re.compile(
    r"(two-factor|2fa|one-time\s+code|authenticator\s+app|enter\s+otp|"
    r"verification\s+code|sms\s+code)",
    re.IGNORECASE,
)
_LOGIN_URL_RE = re.compile(
    r"/(login|signin|sign-in|auth|sso)(?:[/?#]|$)", re.IGNORECASE
)
_PASSWORD_INPUT_RE = re.compile(
    r"<input[^>]+type\s*=\s*['\"]?password['\"]?", re.IGNORECASE
)


@dataclass(frozen=True)
class GateDetection:
    """Detection result indicating whether human takeover is required."""

    detected: bool
    reason: TakeoverReason | None = None
    signal: str = ""


def detect_human_gate(
    *, url: str = "", title: str = "", html: str = ""
) -> GateDetection:
    """Inspect page URL, title, and HTML for CAPTCHA, 2FA, or login gates."""
    combined = f"{title}\n{html}"
    if m := _CAPTCHA_RE.search(combined):
        return GateDetection(True, TakeoverReason.captcha, m.group(0))
    if m := _TWO_FA_RE.search(combined):
        return GateDetection(True, TakeoverReason.two_fa, m.group(0))
    if _PASSWORD_INPUT_RE.search(html) or _LOGIN_URL_RE.search(url):
        return GateDetection(True, TakeoverReason.login, "login_form_or_url")
    return GateDetection(False)
