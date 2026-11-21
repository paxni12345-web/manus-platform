"""Unit tests for packages/docgen/xlsx/builder.py."""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook  # type: ignore[import-untyped]

from packages.docgen.xlsx.builder import WorkbookBuilder


def test_workbook_builder_creates_valid_xlsx_with_formulas_and_charts(
    tmp_path: Path,
) -> None:
    out = tmp_path / "budget.xlsx"
    spec = {
        "theme": "clean-light",
        "sheets": [
            {
                "name": "Budget",
                "headers": ["Category", "Amount"],
                "rows": [
                    ["Cloud", 1000],
                    ["API", 500],
                    ["Total", "=SUM(B2:B3)"],
                ],
                "formats": {"B2:B4": "currency_usd"},
                "charts": [
                    {
                        "kind": "bar",
                        "title": "Spend",
                        "min_col": 2,
                        "min_row": 1,
                        "max_col": 2,
                        "max_row": 3,
                    }
                ],
            }
        ],
    }
    WorkbookBuilder().build(spec, out)
    assert out.is_file()

    wb = load_workbook(out, data_only=False)
    try:
        ws = wb["Budget"]
        assert ws["B4"].value == "=SUM(B2:B3)"
        assert len(ws._charts) == 1  # noqa: SLF001
    finally:
        wb.close()
