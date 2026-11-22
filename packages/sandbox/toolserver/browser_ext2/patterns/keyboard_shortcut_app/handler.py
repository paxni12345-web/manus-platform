"""Keyboard-shortcut-driven app browser pattern handler.

Detects keyboard-first apps exposing aria-keyshortcuts or data-shortcut bindings
and emits press_key actions. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class KeyboardShortcutAppHandler:
    """Dispatches declared keyboard shortcuts in keyboard-driven web apps."""

    pattern_id: str = "keyboard_shortcut_app"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if elements declare aria-keyshortcuts or data-shortcut."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select("[aria-keyshortcuts], [data-shortcut]"))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit press_key actions for declared keyboard shortcuts."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        soup = BeautifulSoup(snapshot.html, "lxml")
        bindings = soup.select("[aria-keyshortcuts], [data-shortcut]")
        if not bindings:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        selected = bindings[:max_attempts]
        actions = tuple(
            PatternAction(
                kind="press_key",
                selector=f"#{el['id']}" if el.get("id") else "body",
                value=str(el.get("aria-keyshortcuts") or el.get("data-shortcut") or ""),
                note="Invoke application keyboard shortcut",
            )
            for el in selected
        )
        shortcuts = [a.value for a in actions]
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted={"shortcuts": shortcuts},
            attempts=min(len(actions), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when command palette or shortcut target became active."""
        if not self.detect(before):
            return False
        a_soup = BeautifulSoup(after.html, "lxml")
        return bool(
            a_soup.select('[data-palette-open="true"], [data-shortcut-invoked="true"]')
        )


HANDLER: PatternHandler = KeyboardShortcutAppHandler()
