"""Login gate detection and human handoff pattern handler (no credential bypass)."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternResult,
)

_AUTH_MARKERS = (
    "sign in",
    "log in",
    "login",
    "two-factor authentication",
    "2fa",
    "enter your verification code",
    "single sign-on",
)


def _classify_auth_gate(soup: BeautifulSoup, text_lower: str) -> str:
    if soup.select_one("input[name='otp'], input[autocomplete='one-time-code']"):
        return "mfa_prompt"
    if soup.select_one("input[type='password']") is not None:
        return "password_login"
    if soup.select_one("[data-sso], .oauth-login, a[href*='oauth']") is not None:
        return "sso_oauth"
    if any(marker in text_lower for marker in _AUTH_MARKERS):
        return "auth_gate"
    return ""


class LoginHandoffHandler:
    """Detects authentication/login gates and always requests human handoff."""

    pattern_id: str = "login_handoff"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a login form, SSO gate, or MFA prompt is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        if soup.select_one(
            "input[type='password'], [data-login-form], #login-form, "
            "input[autocomplete='one-time-code']"
        ):
            return True
        if soup.select_one("form") is not None:
            text_lower = snapshot.text.lower()
            return any(marker in text_lower for marker in _AUTH_MARKERS)
        return False

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Always return requires_handoff=True with zero credential/login actions."""
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )

        soup = BeautifulSoup(snapshot.html, "html.parser")
        auth_kind = _classify_auth_gate(soup, snapshot.text.lower()) or "auth_gate"
        extracted: dict[str, Any] = {
            "auth_kind": auth_kind,
            "url": snapshot.url,
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=False,
            requires_handoff=True,
            handoff_reason=(
                f"Authentication required ({auth_kind}); "
                "human must enter credentials or complete login."
            ),
            actions=(),
            extracted=extracted,
            attempts=0 if max_attempts <= 0 else 1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the login gate is no longer present in the after snapshot."""
        return self.detect(before) and not self.detect(after)


HANDLER = LoginHandoffHandler()

__all__ = ["HANDLER", "LoginHandoffHandler"]
