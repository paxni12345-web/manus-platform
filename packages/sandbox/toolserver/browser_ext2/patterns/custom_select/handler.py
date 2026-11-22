"""Custom non-native select dropdown browser pattern handler.

Detects ARIA combobox/listbox custom dropdowns (not <select>) and emits click
actions on trigger and option elements. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class CustomSelectHandler:
    """Handles custom ARIA combobox/listbox dropdown widgets."""

    pattern_id: str = "custom_select"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a non-native ARIA combobox or custom select exists."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select('[role="combobox"], [data-custom-select]'))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Open custom select trigger and pick the first available option."""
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
        trigger = soup.select_one('[role="combobox"], [data-custom-select]')
        option = soup.select_one('[role="listbox"] [role="option"]')
        trigger_sel = (
            f"#{trigger['id']}"
            if trigger is not None and trigger.get("id")
            else '[role="combobox"]'
        )
        actions: list[PatternAction] = [
            PatternAction(
                kind="click",
                selector=trigger_sel,
                note="Open custom select dropdown",
            )
        ]
        selected_value = ""
        if option is not None and max_attempts >= 2:
            opt_sel = f"#{option['id']}" if option.get("id") else '[role="option"]'
            selected_value = str(
                option.get("data-value") or option.get_text(strip=True)
            )
            actions.append(
                PatternAction(
                    kind="click",
                    selector=opt_sel,
                    value=selected_value,
                    note="Choose custom select option",
                )
            )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted={"selected_value": selected_value},
            attempts=min(len(actions), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if selected option or combobox text changed."""
        if not self.detect(before) or not self.detect(after):
            return False
        b_sel = BeautifulSoup(before.html, "lxml").select_one('[role="combobox"]')
        a_sel = BeautifulSoup(after.html, "lxml").select_one('[role="combobox"]')
        if b_sel is None or a_sel is None:
            return False
        return a_sel.get_text(strip=True) != b_sel.get_text(strip=True)


HANDLER: PatternHandler = CustomSelectHandler()
