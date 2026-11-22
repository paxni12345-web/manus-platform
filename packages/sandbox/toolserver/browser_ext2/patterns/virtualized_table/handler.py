"""Virtualized table pattern handler for Ext2 browser automation."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_GRID_SELECTOR = "[data-virtualized='true'], .virtual-table, [role='grid']"


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    return str(tag.name)


def _extract_table_window(soup: BeautifulSoup) -> dict[str, Any]:
    grid = soup.select_one(_GRID_SELECTOR)
    if grid is None:
        return {}
    total_raw = str(grid.get("aria-rowcount") or grid.get("data-total-rows") or "0")
    start_raw = str(grid.get("data-start-row") or "0")
    total_rows = int(total_raw) if total_raw.isdigit() else 0
    start_row = int(start_raw) if start_raw.isdigit() else 0

    headers = [
        th.get_text(" ", strip=True)
        for th in grid.select("[role='columnheader'], thead th")
        if th.get_text(strip=True)
    ]
    rows: list[list[str]] = []
    for row in grid.select("[role='row'][data-row-index], tbody tr"):
        cells = [
            cell.get_text(" ", strip=True)
            for cell in row.select("[role='gridcell'], td")
        ]
        if cells:
            rows.append(cells)

    return {
        "selector": _css_selector(grid),
        "total_rows": total_rows,
        "start_row": start_row,
        "visible_row_count": len(rows),
        "headers": headers,
        "rows": rows,
    }


class VirtualizedTableHandler:
    """Detects virtualized tables/grids and emits bounded scroll/extract actions."""

    pattern_id: str = "virtualized_table"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a virtualized table or grid with aria-rowcount is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        if soup.select_one("[data-virtualized='true'], .virtual-table") is not None:
            return True
        grid = soup.select_one("[role='grid'][aria-rowcount]")
        if grid is None:
            return False
        raw = str(grid.get("aria-rowcount") or "0")
        visible = len(grid.select("[role='row'][data-row-index], tbody tr"))
        return raw.isdigit() and int(raw) > visible

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Extract visible rows and emit scroll action to load the next window."""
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
        state = _extract_table_window(soup)
        viewport = soup.select_one(".virtual-viewport, [data-virtual-viewport]")
        scroll_target = (
            _css_selector(viewport)
            if viewport is not None
            else str(state.get("selector") or "[role='grid']")
        )
        actions = (
            PatternAction(
                kind="extract",
                selector=str(state.get("selector") or "[role='grid']"),
                value=str(state.get("visible_row_count", 0)),
                note="Extract currently rendered virtualized rows",
            ),
            PatternAction(
                kind="scroll",
                selector=scroll_target,
                value="down:300",
                note="Scroll virtualized viewport to load next row window",
            ),
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions[: max(1, max_attempts)],
            extracted=state,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the rendered row window or row contents shifted."""
        before_state = _extract_table_window(BeautifulSoup(before.html, "html.parser"))
        after_state = _extract_table_window(BeautifulSoup(after.html, "html.parser"))
        if not before_state or not after_state:
            return False
        return bool(
            after_state["start_row"] != before_state["start_row"]
            or after_state["rows"] != before_state["rows"]
        )


HANDLER = VirtualizedTableHandler()

__all__ = ["HANDLER", "VirtualizedTableHandler"]
