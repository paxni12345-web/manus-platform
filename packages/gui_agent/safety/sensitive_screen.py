"""Sensitive screen detection enforcing mandatory human takeover (Rule #16).

Detects password/login, OTP/2FA, payment, and CAPTCHA screens and raises or
returns a TakeoverRequested signal. Never attempts to solve or bypass CAPTCHAs.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiTakeoverTrigger


class TakeoverRequested(Exception):
    """Raised when a sensitive screen requires mandatory human takeover."""

    def __init__(
        self,
        trigger: GuiTakeoverTrigger,
        reason: str,
        matched_signals: tuple[str, ...] = (),
    ) -> None:
        super().__init__(reason)
        self.trigger = trigger
        self.reason = reason
        self.matched_signals = matched_signals


class SensitiveScreenMatch(BaseModel):
    """Structured result from inspecting screen text, title, URL, and a11y labels."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    detected: bool
    trigger: GuiTakeoverTrigger | None = None
    reason: str = ""
    matched_signals: tuple[str, ...] = ()


_RULES: Final[tuple[tuple[GuiTakeoverTrigger, tuple[re.Pattern[str], ...]], ...]] = (
    (
        GuiTakeoverTrigger.captcha,
        (
            re.compile(r"\bcaptcha\b", re.IGNORECASE),
            re.compile(r"\brecaptcha\b", re.IGNORECASE),
            re.compile(r"\bhcaptcha\b", re.IGNORECASE),
            re.compile(r"\bturnstile\b", re.IGNORECASE),
            re.compile(r"verify\s+you\s+are\s+human", re.IGNORECASE),
            re.compile(r"i(?:'m|\s+am)\s+not\s+a\s+robot", re.IGNORECASE),
            re.compile(r"select\s+all\s+images\s+with", re.IGNORECASE),
        ),
    ),
    (
        GuiTakeoverTrigger.otp,
        (
            re.compile(r"\botp\b", re.IGNORECASE),
            re.compile(r"one[- ]time\s+(?:password|passcode|code)", re.IGNORECASE),
            re.compile(r"\b(?:2fa|mfa|totp)\b", re.IGNORECASE),
            re.compile(r"two[- ]factor\s+auth", re.IGNORECASE),
            re.compile(r"verification\s+code", re.IGNORECASE),
            re.compile(r"authenticator\s+app", re.IGNORECASE),
        ),
    ),
    (
        GuiTakeoverTrigger.payment,
        (
            re.compile(r"credit\s+card", re.IGNORECASE),
            re.compile(r"card\s+number", re.IGNORECASE),
            re.compile(r"\b(?:cvv|cvc)\b", re.IGNORECASE),
            re.compile(r"billing\s+address", re.IGNORECASE),
            re.compile(r"\bcheckout\b", re.IGNORECASE),
            re.compile(r"\bpayment\s+(?:method|details|info)\b", re.IGNORECASE),
            re.compile(r"\b(?:iban|routing\s+number)\b", re.IGNORECASE),
        ),
    ),
    (
        GuiTakeoverTrigger.login,
        (
            re.compile(r"\bpassword\b", re.IGNORECASE),
            re.compile(r"\bsign\s+in\b", re.IGNORECASE),
            re.compile(r"\blog\s*in\b", re.IGNORECASE),
            re.compile(r"enter\s+your\s+passcode", re.IGNORECASE),
            re.compile(r"forgot\s+password", re.IGNORECASE),
        ),
    ),
)


class SensitiveScreenDetector:
    """Rule #16 detector for CAPTCHA, OTP, payment, and login screens."""

    def inspect(
        self,
        ocr_text: str,
        *,
        window_title: str = "",
        url: str = "",
        a11y_labels: Sequence[str] = (),
    ) -> SensitiveScreenMatch:
        """Inspect screen signals and return the highest-priority takeover trigger."""
        combined = "\n".join(
            part for part in (ocr_text, window_title, url, *a11y_labels) if part
        )
        if not combined.strip():
            return SensitiveScreenMatch(detected=False)

        for trigger, patterns in _RULES:
            matches = tuple(
                pat.pattern for pat in patterns if pat.search(combined) is not None
            )
            if matches:
                return SensitiveScreenMatch(
                    detected=True,
                    trigger=trigger,
                    reason=(
                        f"Sensitive screen detected ({trigger.value}); "
                        "human takeover required"
                    ),
                    matched_signals=matches,
                )

        return SensitiveScreenMatch(detected=False)

    def assert_safe(
        self,
        ocr_text: str,
        *,
        window_title: str = "",
        url: str = "",
        a11y_labels: Sequence[str] = (),
    ) -> None:
        """Raise TakeoverRequested if any sensitive screen signal is present."""
        result = self.inspect(
            ocr_text,
            window_title=window_title,
            url=url,
            a11y_labels=a11y_labels,
        )
        if result.detected and result.trigger is not None:
            raise TakeoverRequested(
                trigger=result.trigger,
                reason=result.reason,
                matched_signals=result.matched_signals,
            )
