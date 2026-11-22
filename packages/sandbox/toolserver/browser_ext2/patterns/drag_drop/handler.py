"""Drag and drop pattern handler for Ext2 browser automation."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_DRAGGABLE_SEL = "[draggable='true'], [data-draggable], [aria-grabbed]"
_DROP_SEL = "[data-drop-target], .drop-target, [aria-dropeffect]"


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    data_id = tag.get("data-item-id")
    if isinstance(data_id, str) and data_id:
        return f"[data-item-id='{data_id}']"
    return str(tag.name)


def _target_children_ids(soup: BeautifulSoup) -> list[str]:
    target = soup.select_one(_DROP_SEL)
    if target is None:
        return []
    return [
        str(el.get("id") or el.get_text(strip=True))
        for el in target.select(_DRAGGABLE_SEL)
    ]


class DragDropHandler:
    """Detects draggable items and drop targets and emits drag_and_drop actions."""

    pattern_id: str = "drag_drop"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if draggable elements and a drop target are present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        has_drag = soup.select_one(_DRAGGABLE_SEL) is not None
        has_drop = soup.select_one(_DROP_SEL) is not None
        return has_drag and has_drop

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit drag_and_drop action from first draggable source to drop target."""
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
        draggables = soup.select(_DRAGGABLE_SEL)
        drop_targets = soup.select(_DROP_SEL)
        source = draggables[0]
        target = drop_targets[-1]

        actions = (
            PatternAction(
                kind="drag_and_drop",
                selector=_css_selector(source),
                value=_css_selector(target),
                note="Drag item into target container",
            ),
        )
        extracted: dict[str, Any] = {
            "source_selector": _css_selector(source),
            "target_selector": _css_selector(target),
            "draggable_count": len(draggables),
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted=extracted,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that an item moved into the drop target container."""
        before_items = _target_children_ids(BeautifulSoup(before.html, "html.parser"))
        after_items = _target_children_ids(BeautifulSoup(after.html, "html.parser"))
        return len(after_items) != len(before_items) or after_items != before_items


HANDLER = DragDropHandler()

__all__ = ["HANDLER", "DragDropHandler"]
