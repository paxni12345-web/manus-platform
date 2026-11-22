"""Thai input / IME composition browser pattern handler.

Detects Thai-language inputs or IME composition fields and emits
composition-aware text entry actions. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


def _has_thai_chars(text: str) -> bool:
    return any("\u0e00" <= ch <= "\u0e7f" for ch in text)


class ThaiInputImeHandler:
    """Handles Thai-language IME composition inputs."""

    pattern_id: str = "thai_input_ime"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a Thai IME input or lang="th" form field is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select('[data-ime-lang="th"], input[lang="th"], textarea[lang="th"]'):
            return True
        html_tag = soup.select_one("html[lang='th']")
        return html_tag is not None and bool(soup.select("input, textarea"))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit click + ime_compose actions for Thai text input."""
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
        field = soup.select_one(
            '[data-ime-lang="th"], input[lang="th"], '
            'textarea[lang="th"], input, textarea'
        )
        selector = (
            f"#{field['id']}" if field is not None and field.get("id") else "input"
        )
        sample_text = str(snapshot.metadata.get("thai_text") or "สวัสดีครับ")
        actions: list[PatternAction] = [
            PatternAction(kind="click", selector=selector, note="Focus Thai IME field")
        ]
        if max_attempts >= 2:
            actions.append(
                PatternAction(
                    kind="ime_compose",
                    selector=selector,
                    value=sample_text,
                    note="Commit Thai text with IME composition events",
                )
            )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted={
                "selector": selector,
                "contains_thai": _has_thai_chars(sample_text),
            },
            attempts=min(len(actions), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when Thai text is committed in the after snapshot."""
        if not self.detect(before):
            return False
        a_soup = BeautifulSoup(after.html, "lxml")
        committed = a_soup.select_one("[data-ime-value]")
        if committed is not None:
            return _has_thai_chars(str(committed.get("data-ime-value", "")))
        return _has_thai_chars(after.text) and after.text != before.text


HANDLER: PatternHandler = ThaiInputImeHandler()
