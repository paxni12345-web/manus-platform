"""Unit tests for packages/docgen/xlsx/formatting.py."""

from __future__ import annotations

from openpyxl import Workbook  # type: ignore[import-untyped]

from packages.docgen.xlsx.formatting import (
    NUMBER_FORMATS,
    apply_conditional_highlight,
    apply_number_format,
    freeze_panes,
    style_header_row,
)


def test_formatting_and_freeze_panes_applied() -> None:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Item", "Amount"])
    ws.append(["A", 1250.5])

    style_header_row(ws, row_idx=1, theme="clean-light")
    apply_number_format(ws, "B2:B2", "currency_thb")
    apply_conditional_highlight(ws, "B2:B2", formula=["1000"])
    freeze_panes(ws, "A2")

    assert ws["A1"].font.bold is True
    assert ws["B2"].number_format == NUMBER_FORMATS["currency_thb"]
    assert ws.freeze_panes == "A2"
    assert len(ws.conditional_formatting) == 1
