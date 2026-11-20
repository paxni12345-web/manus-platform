"""Unit tests for evals/graders/csv_check.py."""

from __future__ import annotations

import csv
import importlib
from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.csv_check import CsvCheckGrader

_REPO_ROOT = Path(__file__).resolve().parents[4]


async def test_csv_check_schema_duplicates_and_dates(tmp_path: Path) -> None:
    """Validates required_columns, no_duplicates, and date_format on CSV files."""
    grader = CsvCheckGrader()
    csv_file = tmp_path / "cleaned_orders.csv"
    csv_file.write_text(
        "date,region,total_usd\n2026-01-15,Bangkok,100.00\n2026-02-01,ChiangMai,250.00\n",
        encoding="utf-8",
    )
    ctx = EvalTargetContext(task_id="T19", workspace_dir=tmp_path)
    params = {
        "path": "cleaned_orders.csv",
        "no_duplicates": True,
        "required_columns": ["date", "region", "total_usd"],
        "date_format": "%Y-%m-%d",
    }
    ok = await grader.grade(ctx, params)
    assert ok.passed is True

    csv_file.write_text(
        "date,region,total_usd\n01/15/2026,Bangkok,100\n01/15/2026,Bangkok,100\n",
        encoding="utf-8",
    )
    bad = await grader.grade(ctx, params)
    assert bad.passed is False
    assert "duplicate" in bad.notes
    assert "invalid dates" in bad.notes


async def test_csv_check_xlsx_formulas_and_html_fixture_match(tmp_path: Path) -> None:
    """Verifies Excel =SUM( formulas and exact parity against HTML table fixture."""
    grader = CsvCheckGrader()
    openpyxl = importlib.import_module("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Category", "Amount"])
    ws.append(["Income", 1000])
    ws.append(["Total", "=SUM(B2:B2)"])
    wb.save(tmp_path / "budget.xlsx")

    ctx = EvalTargetContext(
        task_id="T07",
        workspace_dir=tmp_path,
        repo_root=_REPO_ROOT,
    )
    xlsx_ok = await grader.grade(
        ctx,
        {
            "path": "budget.xlsx",
            "require_excel_formulas": True,
            "expected_formula_prefix": "=SUM(",
        },
    )
    assert xlsx_ok.passed is True

    fixture_html = tmp_path / "table.html"
    fixture_html.write_text(
        "<table><tr><th>sku</th><th>qty</th></tr><tr><td>A1</td><td>3</td></tr></table>",
        encoding="utf-8",
    )
    with (tmp_path / "table.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sku", "qty"])
        w.writerow(["A1", "3"])

    html_ok = await grader.grade(
        ctx,
        {
            "path": "table.csv",
            "match_fixture_html": str(fixture_html),
            "exact_rows_and_columns": True,
        },
    )
    assert html_ok.passed is True
