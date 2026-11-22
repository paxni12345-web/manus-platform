"""Hover-triggered menu browser pattern handler.

Detects menus revealed on pointer hover and emits hover + submenu click
actions. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class HoverMenuHandler:
    """Handles hover-triggered navigation/flyout menus."""

    pattern_id: str = "hover_menu"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a hover-triggered menu container is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select('[data-hover-menu], [aria-haspopup="menu"]'))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit hover on trigger followed by click on first submenu item."""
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
        trigger = soup.select_one('[data-hover-trigger], [aria-haspopup="menu"]')
        item = soup.select_one(
            '[data-hover-menu] [role="menuitem"], [data-hover-menu] a'
        )
        trigger_sel = (
            f"#{trigger['id']}"
            if trigger is not None and trigger.get("id")
            else '[aria-haspopup="menu"]'
        )
        actions: list[PatternAction] = [
            PatternAction(kind="hover", selector=trigger_sel, note="Reveal hover menu")
        ]
        if item is not None and max_attempts >= 2:
            item_sel = f"#{item['id']}" if item.get("id") else '[role="menuitem"]'
            actions.append(
                PatternAction(
                    kind="click",
                    selector=item_sel,
                    value=item.get_text(strip=True),
                    note="Select submenu item",
                )
            )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted={"trigger_selector": trigger_sel},
            attempts=min(len(actions), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when hover submenu became visible/expanded in after."""
        if not self.detect(before):
            return False
        a_soup = BeautifulSoup(after.html, "lxml")
        return bool(a_soup.select('[aria-expanded="true"], [data-hover-open="true"]'))


HANDLER: PatternHandler = HoverMenuHandler()
