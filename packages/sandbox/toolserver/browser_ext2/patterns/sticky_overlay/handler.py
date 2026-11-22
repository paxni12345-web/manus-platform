"""Sticky overlay browser pattern handler.

Detects fixed/sticky headers or floating overlays that obscure target content
and emits scroll-offset or dismiss actions. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class StickyOverlayHandler:
    """Detects sticky/fixed overlays obscuring content and clears or offsets them."""

    pattern_id: str = "sticky_overlay"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a sticky/fixed overlay element is marked active."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(
            soup.select(
                '[data-sticky-overlay="true"], .sticky-banner, [data-obscuring="true"]'
            )
        )

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Dismiss sticky overlay if closable, otherwise scroll with offset."""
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
        dismiss_btn = soup.select_one(
            "[data-overlay-dismiss], [data-sticky-overlay] button"
        )
        if dismiss_btn is not None:
            selector = (
                f"#{dismiss_btn['id']}"
                if dismiss_btn.get("id")
                else "[data-overlay-dismiss]"
            )
            action = PatternAction(
                kind="click",
                selector=selector,
                note="Dismiss sticky overlay",
            )
        else:
            action = PatternAction(
                kind="scroll_by",
                value="-120",
                note="Scroll offset to clear sticky header",
            )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={"strategy": action.kind},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when sticky overlay is no longer obscuring content."""
        return self.detect(before) and not self.detect(after)


HANDLER: PatternHandler = StickyOverlayHandler()
