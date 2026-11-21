"""Unit tests for packages/skills/builtin/xlsx/scripts/scan_formulas.py."""

from __future__ import annotations

from pathlib import Path

import openpyxl  # type: ignore[import-untyped]

from packages.skills.builtin.xlsx.scripts.scan_formulas import scan_formulas


def test_scan_formulas_detects_ref_and_div_errors(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "model.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Summary"
    ws["A1"] = "=SUM(B1:B2)"
    ws["B1"] = "#REF!"
    ws["C3"] = "#DIV/0!"
    wb.save(xlsx_path)

    report = scan_formulas(xlsx_path)
    assert report["ok"] is False
    assert report["error_count"] == 2
    cells = {err["cell"] for err in report["errors"]}
    assert cells == {"B1", "C3"}
