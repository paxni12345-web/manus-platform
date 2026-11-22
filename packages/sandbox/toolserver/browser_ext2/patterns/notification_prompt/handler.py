"""Notification permission prompt browser pattern handler.

Detects web push / browser notification permission banners and dismisses them
safely. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class NotificationPromptHandler:
    """Dismisses non-essential web notification permission prompts."""

    pattern_id: str = "notification_prompt"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a notification permission banner/prompt is active."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select('[data-permission="notifications"], [data-notification-prompt]'):
            return True
        lowered = snapshot.text.lower()
        return "enable notifications" in lowered or "ขอสิทธิ์แจ้งเตือน" in lowered

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Click dismiss/deny on the notification prompt."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        soup = BeautifulSoup(snapshot.html, "lxml")
        deny_btn = soup.select_one("[data-notification-deny], [data-permission-deny]")
        selector = (
            f"#{deny_btn['id']}"
            if deny_btn is not None and deny_btn.get("id")
            else "[data-notification-deny]"
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="click",
                    selector=selector,
                    note="Dismiss notification permission prompt",
                ),
            ),
            extracted={"decision": "deny", "selector": selector},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when notification prompt is gone in after snapshot."""
        return self.detect(before) and not self.detect(after)


HANDLER: PatternHandler = NotificationPromptHandler()
