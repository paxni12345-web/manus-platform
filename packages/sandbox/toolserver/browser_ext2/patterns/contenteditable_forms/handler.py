"""Contenteditable rich-text form browser pattern handler.

Detects contenteditable="true" surfaces and emits focus + text-entry actions
instead of standard <input>.value assignment. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class ContenteditableFormsHandler:
    """Handles contenteditable rich-text editors and inline editable forms."""

    pattern_id: str = "contenteditable_forms"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an active contenteditable="true" element exists."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select('[contenteditable="true"]'))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit focus and type actions for the contenteditable region."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        soup = BeautifulSoup(snapshot.html, "lxml")
        editors = soup.select('[contenteditable="true"]')
        if not editors:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        editor = editors[0]
        selector = (
            f"#{editor['id']}" if editor.get("id") else '[contenteditable="true"]'
        )
        draft_value = str(
            snapshot.metadata.get("draft_text")
            or editor.get("data-placeholder")
            or "Draft note"
        )
        actions: list[PatternAction] = [
            PatternAction(
                kind="click", selector=selector, note="Focus contenteditable"
            ),
        ]
        if max_attempts >= 2:
            actions.append(
                PatternAction(
                    kind="type",
                    selector=selector,
                    value=draft_value,
                    note="Enter text into contenteditable surface",
                )
            )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted={"editor_selector": selector, "editor_count": len(editors)},
            attempts=min(len(actions), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if contenteditable text changed between before and after."""
        if not self.detect(before) or not self.detect(after):
            return False
        b_el = BeautifulSoup(before.html, "lxml").select_one('[contenteditable="true"]')
        a_el = BeautifulSoup(after.html, "lxml").select_one('[contenteditable="true"]')
        if b_el is None or a_el is None:
            return False
        return a_el.get_text(strip=True) != b_el.get_text(strip=True)


HANDLER: PatternHandler = ContenteditableFormsHandler()
