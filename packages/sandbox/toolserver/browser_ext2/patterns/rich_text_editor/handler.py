"""Rich text editor pattern handler for Ext2 browser automation."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_EDITOR_SELECTOR = (
    "[contenteditable='true'], .ql-editor, .ProseMirror, "
    "[role='textbox'][aria-multiline='true']"
)


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    return str(tag.name)


class RichTextEditorHandler:
    """Detects WYSIWYG / contenteditable editors and emits bounded edit actions."""

    pattern_id: str = "rich_text_editor"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a contenteditable or rich text editor is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return soup.select_one(_EDITOR_SELECTOR) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit focus, type, and optional formatting toolbar click actions."""
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        if max_attempts <= 0:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                attempts=0,
            )

        soup = BeautifulSoup(snapshot.html, "html.parser")
        editor = soup.select_one(_EDITOR_SELECTOR)
        if editor is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )

        selector = _css_selector(editor)
        draft = str(snapshot.metadata.get("draft_text") or "Updated rich text content.")
        actions: list[PatternAction] = [
            PatternAction(kind="focus", selector=selector, note="Focus editor"),
            PatternAction(
                kind="type",
                selector=selector,
                value=draft,
                note="Insert rich text content",
            ),
        ]

        bold_btn = soup.select_one(
            "button[data-format='bold'], button[aria-label*='Bold']"
        )
        if bold_btn is not None and max_attempts >= 2:
            actions.append(
                PatternAction(
                    kind="click",
                    selector=_css_selector(bold_btn),
                    value="bold",
                    note="Apply bold formatting",
                )
            )

        toolbar_buttons = [
            btn.get_text(" ", strip=True)
            for btn in soup.select(".editor-toolbar button, [role='toolbar'] button")
            if btn.get_text(strip=True)
        ]
        extracted: dict[str, Any] = {
            "selector": selector,
            "initial_text": editor.get_text(" ", strip=True),
            "toolbar_actions": toolbar_buttons,
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted=extracted,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the editor text or HTML content changed."""
        before_ed = BeautifulSoup(before.html, "html.parser").select_one(
            _EDITOR_SELECTOR
        )
        after_ed = BeautifulSoup(after.html, "html.parser").select_one(_EDITOR_SELECTOR)
        if before_ed is None or after_ed is None:
            return False
        return before_ed.decode_contents().strip() != after_ed.decode_contents().strip()


HANDLER = RichTextEditorHandler()

__all__ = ["HANDLER", "RichTextEditorHandler"]
