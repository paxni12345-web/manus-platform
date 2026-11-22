"""CAPTCHA detection and human handoff pattern handler (no bypass/solve)."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternResult,
)

_CAPTCHA_SELECTORS = (
    ".g-recaptcha",
    ".h-captcha",
    ".cf-turnstile",
    "altcha-widget",
    "[data-sitekey]",
    "iframe[src*='recaptcha']",
    "iframe[src*='hcaptcha']",
    "iframe[src*='turnstile']",
)
_CAPTCHA_TEXT_MARKERS = (
    "verify you are human",
    "i am not a robot",
    "complete the captcha",
    "security check",
    "captcha",
)


def _detect_provider(soup: BeautifulSoup, text_lower: str) -> str:
    if soup.select_one(".g-recaptcha, iframe[src*='recaptcha']") is not None:
        return "recaptcha"
    if soup.select_one(".h-captcha, iframe[src*='hcaptcha']") is not None:
        return "hcaptcha"
    if soup.select_one(".cf-turnstile, iframe[src*='turnstile']") is not None:
        return "cloudflare_turnstile"
    if soup.select_one("altcha-widget") is not None:
        return "altcha"
    if any(marker in text_lower for marker in _CAPTCHA_TEXT_MARKERS):
        return "generic_captcha"
    return ""


class CaptchaDetectHandoffHandler:
    """Detects CAPTCHA / anti-bot challenges and always requests human handoff."""

    pattern_id: str = "captcha_detect_handoff"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if any CAPTCHA or human-verification gate is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        if soup.select_one(", ".join(_CAPTCHA_SELECTORS)) is not None:
            return True
        text_lower = snapshot.text.lower()
        return any(marker in text_lower for marker in _CAPTCHA_TEXT_MARKERS)

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Always return requires_handoff=True with zero actions when detected."""
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )

        soup = BeautifulSoup(snapshot.html, "html.parser")
        provider = _detect_provider(soup, snapshot.text.lower()) or "unknown"
        extracted: dict[str, Any] = {
            "provider": provider,
            "url": snapshot.url,
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=False,
            requires_handoff=True,
            handoff_reason=(
                f"Human verification required ({provider}); "
                "automated CAPTCHA solving or bypass is prohibited."
            ),
            actions=(),
            extracted=extracted,
            attempts=0 if max_attempts <= 0 else 1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that a human resolved the CAPTCHA gate in the after snapshot."""
        return self.detect(before) and not self.detect(after)


HANDLER = CaptchaDetectHandoffHandler()

__all__ = ["HANDLER", "CaptchaDetectHandoffHandler"]
