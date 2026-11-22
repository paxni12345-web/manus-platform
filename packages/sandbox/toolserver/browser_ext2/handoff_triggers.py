"""Human handoff trigger detector for CAPTCHA, login, OTP, payment, and ToS.

STRICT RULE #16: Never solve, bypass, or auto-accept these gates. Always stop
and return requires_handoff=True with a clear reason.
Callers: browser_ext2 core loop, pattern handlers.
Constraints: ADR-003 compliant; no Playwright dependency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from bs4 import BeautifulSoup


class HandoffCategory(StrEnum):
    """Categories requiring immediate human takeover."""

    CAPTCHA = "captcha"
    LOGIN = "login"
    OTP_2FA = "otp_2fa"
    PAYMENT = "payment"
    LEGAL_TOS = "legal_tos"


@dataclass(frozen=True, slots=True)
class HandoffDecision:
    """Result of scanning a page for human-takeover triggers."""

    requires_handoff: bool
    category: HandoffCategory | None = None
    reason: str = ""
    matched_signals: tuple[str, ...] = ()


_RULES: tuple[tuple[HandoffCategory, re.Pattern[str], str], ...] = (
    (
        HandoffCategory.CAPTCHA,
        re.compile(
            r"recaptcha|hcaptcha|cf-turnstile|turnstile|altcha|"
            r"verify\s+you\s+are\s+human|i\s+am\s+not\s+a\s+robot|"
            r"captcha|ยืนยันว่าคุณไม่ใช่โปรแกรมอัตโนมัติ",
            re.IGNORECASE,
        ),
        "CAPTCHA or anti-bot verification detected; human takeover required.",
    ),
    (
        HandoffCategory.OTP_2FA,
        re.compile(
            r"\botp\b|one[- ]time\s+pass(word|code)|2fa|two[- ]factor|"
            r"verification\s+code|รหัส\s*otp|ยืนยันตัวตน\s*2\s*ชั้น",
            re.IGNORECASE,
        ),
        "OTP / 2FA verification detected; human takeover required.",
    ),
    (
        HandoffCategory.PAYMENT,
        re.compile(
            r"card\s+number|cvv|cvc|credit\s+card|checkout|pay\s+now|"
            r"agree\s*&\s*buy|place\s+order|ชำระเงิน|บัตรเครดิต",
            re.IGNORECASE,
        ),
        "Payment or checkout flow detected; human takeover required.",
    ),
    (
        HandoffCategory.LOGIN,
        re.compile(
            r"sign\s+in|log\s+in|login\s+required|enter\s+your\s+password|"
            r"type=['\"]password['\"]|เข้าสู่ระบบ|รหัสผ่าน",
            re.IGNORECASE,
        ),
        "Authentication / login wall detected; human takeover required.",
    ),
    (
        HandoffCategory.LEGAL_TOS,
        re.compile(
            r"terms\s+of\s+service|terms\s+and\s+conditions|privacy\s+policy|"
            r"i\s+agree\s+to\s+the\s+terms|accept\s+terms|ข้อตกลงการใช้งาน",
            re.IGNORECASE,
        ),
        "Binding legal/ToS acceptance detected; human takeover required.",
    ),
)


def detect_handoff_trigger(
    html: str,
    *,
    url: str = "",
) -> HandoffDecision:
    """Inspect HTML and URL for any Rule #16 human handoff trigger."""
    soup = BeautifulSoup(html, "html.parser")
    has_password_input = soup.find("input", {"type": "password"}) is not None
    corpus = f"{url}\n{html}"

    for category, pattern, reason in _RULES:
        matches = [m.group(0) for m in pattern.finditer(corpus)]
        if category == HandoffCategory.LOGIN and has_password_input:
            matches.append("input[type=password]")
        if matches:
            unique_signals = tuple(dict.fromkeys(matches))[:5]
            return HandoffDecision(
                requires_handoff=True,
                category=category,
                reason=reason,
                matched_signals=unique_signals,
            )

    return HandoffDecision(requires_handoff=False)
