"""Tabs and accordion browser pattern handler.

Detects ARIA tabs (role="tab") and collapsible accordions (aria-expanded or
details/summary) and emits click actions to reveal hidden panels. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)

_INACTIVE_SELECTOR = (
    '[role="tab"][aria-selected="false"], '
    '[aria-expanded="false"], details:not([open]) > summary'
)


class TabsAccordionHandler:
    """Expands inactive tabs or collapsed accordion sections."""

    pattern_id: str = "tabs_accordion"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if tabs or accordion triggers are present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(
            soup.select(
                '[role="tab"], [aria-expanded="false"], details:not([open]) > summary'
            )
        )

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit click actions for inactive tabs or collapsed accordion items."""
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
        targets = soup.select(_INACTIVE_SELECTOR)
        if not targets:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(),
                extracted={"already_expanded": True},
                attempts=1,
            )
        selected = targets[:max_attempts]
        actions = tuple(
            PatternAction(
                kind="click",
                selector=f"#{el['id']}" if el.get("id") else '[role="tab"]',
                value=el.get_text(strip=True),
                note="Activate tab or expand accordion",
            )
            for el in selected
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted={"collapsed_count": len(targets)},
            attempts=min(len(selected), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when fewer collapsed/inactive triggers remain."""
        if not self.detect(before):
            return False
        b_cnt = len(BeautifulSoup(before.html, "lxml").select(_INACTIVE_SELECTOR))
        a_cnt = len(BeautifulSoup(after.html, "lxml").select(_INACTIVE_SELECTOR))
        return a_cnt < b_cnt


HANDLER: PatternHandler = TabsAccordionHandler()
