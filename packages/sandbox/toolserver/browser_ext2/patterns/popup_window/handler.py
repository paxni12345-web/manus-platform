"""Popup window browser pattern handler.

Detects modal/popup dialogs or window.open triggers and emits safe focus or
dismiss actions. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class PopupWindowHandler:
    """Detects popup dialogs/windows and emits close or focus actions."""

    pattern_id: str = "popup_window"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an open popup dialog or popup trigger is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(
            soup.select(
                '[role="dialog"][aria-modal="true"], '
                'dialog[open], [data-popup-window="open"]'
            )
        )

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit click action on the popup close button or confirm trigger."""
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
        close_btn = soup.select_one(
            '[data-popup-close], button[aria-label*="close" i], .popup-close'
        )
        selector = (
            f"#{close_btn['id']}"
            if close_btn is not None and close_btn.get("id")
            else '[data-popup-close], button[aria-label*="close" i]'
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="click",
                    selector=selector,
                    note="Close popup window",
                ),
            ),
            extracted={"close_selector": selector},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when popup was open before and closed after."""
        return self.detect(before) and not self.detect(after)


HANDLER: PatternHandler = PopupWindowHandler()
