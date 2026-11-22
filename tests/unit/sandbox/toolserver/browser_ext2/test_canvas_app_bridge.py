"""Unit tests for browser_ext2.canvas_app_bridge."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.canvas_app_bridge import (
    CanvasGridGeometry,
    FakeCanvasSpreadsheet,
    plan_cell_edit,
)


def test_fills_cell_in_spreadsheet_web() -> None:
    geom = CanvasGridGeometry(
        origin_x=0.0,
        origin_y=0.0,
        col_width=100.0,
        row_height=30.0,
    )
    sheet = FakeCanvasSpreadsheet(geom)
    actions = plan_cell_edit("B2", "42500", geom)
    sheet.apply(actions)
    assert sheet.get_cell("B2") == "42500"

    actions_c3 = plan_cell_edit("C3", "Total", geom)
    sheet.apply(actions_c3)
    assert sheet.get_cell("C3") == "Total"
