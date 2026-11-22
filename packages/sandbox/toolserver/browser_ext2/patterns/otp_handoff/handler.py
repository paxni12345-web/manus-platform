"""OTP / 2FA handoff browser pattern handler.

Detects one-time password (OTP) or two-factor authentication gates and
returns a bounded human handoff signal without attempting bypass.
ADR-003 compliant; offline DOM snapshot only.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternHandler,
    PatternResult,
)

_OTP_KEYWORDS = (
    "one-time password",
    "verification code",
    "2fa",
    "two-factor",
    "otp",
    "รหัส otp",
    "รหัสยืนยัน",
)


class OtpHandoffHandler:
    """Detects OTP/2FA verification gates and requests human handoff."""

    pattern_id: str = "otp_handoff"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True when an OTP or 2FA challenge is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select('input[autocomplete="one-time-code"], [data-otp-input]'):
            return True
        lowered = snapshot.text.lower()
        return any(keyword in lowered for keyword in _OTP_KEYWORDS)

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Return a human handoff result; never auto-fill or bypass OTP."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                requires_handoff=False,
                attempts=1,
            )
        soup = BeautifulSoup(snapshot.html, "lxml")
        otp_inputs = soup.select(
            'input[autocomplete="one-time-code"], '
            'input[name*="otp" i], [data-otp-input]'
        )
        channel_el = soup.select_one("[data-otp-channel]")
        channel = (
            str(channel_el.get("data-otp-channel", "unknown"))
            if channel_el is not None
            else "unknown"
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=False,
            requires_handoff=True,
            handoff_reason="OTP / 2FA verification requires human input.",
            actions=(),
            extracted={"input_count": len(otp_inputs), "channel": channel},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if the OTP gate was present before and cleared after."""
        if not self.detect(before):
            return False
        if self.detect(after):
            return False
        lowered = after.text.lower()
        return any(
            token in lowered
            for token in ("verified", "authenticated", "dashboard", "สำเร็จ")
        )


HANDLER: PatternHandler = OtpHandoffHandler()
