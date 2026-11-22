"""Bridge for interacting with <canvas>-based apps (e.g. web spreadsheets).

Maps logical cell coordinates (e.g. 'B2') to pixel coordinates and emits
deterministic click + keyboard action sequences.
Callers: browser_ext2 canvas_app pattern.
Constraints: ADR-003 compliant; no Playwright dependency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_CELL_REF_RE = re.compile(r"^([A-Za-z]+)([1-9][0-9]*)$")


@dataclass(frozen=True, slots=True)
class CanvasGridGeometry:
    """Pixel geometry of a canvas-rendered spreadsheet/grid."""

    origin_x: float
    origin_y: float
    col_width: float
    row_height: float
    header_width: float = 40.0
    header_height: float = 28.0


@dataclass(frozen=True, slots=True)
class CanvasAction:
    """Single low-level pointer or keyboard action on a canvas app."""

    kind: str  # "click_xy", "double_click_xy", "type_text", "press_key"
    x: float = 0.0
    y: float = 0.0
    text: str = ""
    key: str = ""


def parse_cell_ref(cell_ref: str) -> tuple[int, int]:
    """Convert A1-style reference to 0-based (col, row) indices."""
    match = _CELL_REF_RE.match(cell_ref.strip())
    if not match:
        raise ValueError(f"Invalid cell reference: {cell_ref!r}")
    col_letters, row_str = match.groups()
    col_idx = 0
    for ch in col_letters.upper():
        col_idx = col_idx * 26 + (ord(ch) - ord("A") + 1)
    return (col_idx - 1, int(row_str) - 1)


def cell_center_xy(
    cell_ref: str,
    geometry: CanvasGridGeometry,
) -> tuple[float, float]:
    """Compute the pixel center (x, y) of a logical spreadsheet cell."""
    col, row = parse_cell_ref(cell_ref)
    x = geometry.origin_x + geometry.header_width + (col + 0.5) * geometry.col_width
    y = geometry.origin_y + geometry.header_height + (row + 0.5) * geometry.row_height
    return (round(x, 2), round(y, 2))


def plan_cell_edit(
    cell_ref: str,
    value: str,
    geometry: CanvasGridGeometry,
) -> tuple[CanvasAction, ...]:
    """Produce click + type + Enter actions to fill a cell in a canvas spreadsheet."""
    x, y = cell_center_xy(cell_ref, geometry)
    return (
        CanvasAction(kind="double_click_xy", x=x, y=y),
        CanvasAction(kind="type_text", text=value),
        CanvasAction(kind="press_key", key="Enter"),
    )


class FakeCanvasSpreadsheet:
    """Offline canvas spreadsheet simulator for deterministic testing."""

    def __init__(self, geometry: CanvasGridGeometry) -> None:
        self.geometry = geometry
        self.cells: dict[tuple[int, int], str] = {}
        self._active_cell: tuple[int, int] | None = None

    def _xy_to_cell(self, x: float, y: float) -> tuple[int, int]:
        col = int(
            (x - self.geometry.origin_x - self.geometry.header_width)
            // self.geometry.col_width
        )
        row = int(
            (y - self.geometry.origin_y - self.geometry.header_height)
            // self.geometry.row_height
        )
        return (max(0, col), max(0, row))

    def apply(self, actions: tuple[CanvasAction, ...]) -> None:
        """Execute a sequence of CanvasActions against the simulated grid."""
        pending_value: str | None = None
        for act in actions:
            if act.kind in {"click_xy", "double_click_xy"}:
                self._active_cell = self._xy_to_cell(act.x, act.y)
            elif act.kind == "type_text" and self._active_cell is not None:
                pending_value = act.text
            elif (
                act.kind == "press_key"
                and act.key == "Enter"
                and self._active_cell is not None
                and pending_value is not None
            ):
                self.cells[self._active_cell] = pending_value
                pending_value = None

    def get_cell(self, cell_ref: str) -> str:
        """Read the current value of a logical cell reference."""
        return self.cells.get(parse_cell_ref(cell_ref), "")
