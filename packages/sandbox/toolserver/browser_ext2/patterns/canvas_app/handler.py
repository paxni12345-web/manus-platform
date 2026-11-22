"""Canvas app pattern handler for Ext2 browser automation."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    return str(tag.name)


def _canvas_state(soup: BeautifulSoup) -> dict[str, Any]:
    canvas = soup.select_one("canvas")
    if canvas is None:
        return {}
    tools = [
        btn.get_text(" ", strip=True)
        for btn in soup.select("[data-canvas-tool], .canvas-toolbar button")
        if btn.get_text(strip=True)
    ]
    return {
        "selector": _css_selector(canvas),
        "width": str(canvas.get("width") or "auto"),
        "height": str(canvas.get("height") or "auto"),
        "strokes": str(canvas.get("data-strokes") or "0"),
        "tools": tools,
    }


class CanvasAppHandler:
    """Detects HTML5 canvas applications and emits bounded interaction actions."""

    pattern_id: str = "canvas_app"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an interactive <canvas> element is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return soup.select_one("canvas") is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit tool selection and bounded canvas draw/click actions."""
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
        state = _canvas_state(soup)
        actions: list[PatternAction] = []

        tool_btn = soup.select_one("[data-canvas-tool], .canvas-toolbar button")
        if tool_btn is not None:
            actions.append(
                PatternAction(
                    kind="click",
                    selector=_css_selector(tool_btn),
                    value=tool_btn.get_text(" ", strip=True),
                    note="Select canvas tool",
                )
            )

        actions.append(
            PatternAction(
                kind="canvas_draw",
                selector=str(state.get("selector") or "canvas"),
                value="10,10->120,80",
                note="Draw bounded stroke on canvas",
            )
        )

        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions[: max(1, max_attempts)]),
            extracted=state,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that canvas stroke count or dirty state changed."""
        before_soup = BeautifulSoup(before.html, "html.parser")
        after_soup = BeautifulSoup(after.html, "html.parser")
        before_canvas = before_soup.select_one("canvas")
        after_canvas = after_soup.select_one("canvas")
        if before_canvas is None or after_canvas is None:
            return False
        before_strokes = str(before_canvas.get("data-strokes") or "0")
        after_strokes = str(after_canvas.get("data-strokes") or "0")
        after_dirty = str(after_canvas.get("data-dirty") or "").lower() == "true"
        return after_strokes != before_strokes or after_dirty


HANDLER = CanvasAppHandler()

__all__ = ["HANDLER", "CanvasAppHandler"]
