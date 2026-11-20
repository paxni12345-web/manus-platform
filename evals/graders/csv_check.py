"""Grader validating CSV tables, Excel formulas, HTML fixture parity, and date/dupes.

Callers: evals/runner.py and unit tests.
Constraints: Uses stdlib csv, openpyxl, and bs4 locally; zero network calls.
"""

from __future__ import annotations

import csv
import importlib
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from evals.grader_base import (
    EvalTargetContext,
    GradeResult,
    resolve_fixture_path,
    resolve_workspace_path,
)


class CsvCheckGrader:
    """Validates CSV schema/duplicates/dates, Excel formulas, and HTML table match."""

    grader_type = "csv_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Dispatch CSV/XLSX checks based on configured params."""
        raw_path = str(params.get("path") or params.get("source") or "").strip()
        if not raw_path:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing 'path' or 'source' parameter",
            )
        target = resolve_workspace_path(ctx.workspace_dir, raw_path)
        if not target.is_file():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"Tabular file not found: {raw_path}",
            )

        if bool(params.get("require_excel_formulas", False)) or (
            target.suffix.lower() == ".xlsx"
        ):
            return _check_xlsx(target, params)

        headers, rows = _read_csv_rows(target)
        if headers is None:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"Empty CSV file: {raw_path}",
            )

        failures: list[str] = []
        checks = 1
        passed_checks = 1 if rows else 0
        if not rows:
            failures.append("CSV has zero data rows")

        req_cols = [str(c) for c in (params.get("required_columns") or ())]
        if req_cols:
            checks += 1
            missing = [c for c in req_cols if c not in headers]
            if not missing:
                passed_checks += 1
            else:
                failures.append(f"missing columns {missing}")

        if bool(params.get("no_duplicates", False)):
            checks += 1
            if len({tuple(r) for r in rows}) == len(rows):
                passed_checks += 1
            else:
                failures.append("duplicate rows detected")

        date_fmt = params.get("date_format")
        if isinstance(date_fmt, str) and date_fmt and "date" in headers:
            checks += 1
            idx = headers.index("date")
            bad = _invalid_dates(rows, idx, date_fmt)
            if not bad:
                passed_checks += 1
            else:
                failures.append(f"invalid dates matching {date_fmt!r}: {bad[:3]}")

        fixture_ref = params.get("match_fixture_html")
        if isinstance(fixture_ref, str) and fixture_ref.strip():
            checks += 1
            err = _compare_html_table(
                ctx,
                fixture_ref.strip(),
                headers,
                rows,
                exact=bool(params.get("exact_rows_and_columns", True)),
            )
            if err is None:
                passed_checks += 1
            else:
                failures.append(err)

        if bool(params.get("verify_monthly_totals", False)):
            checks += 1
            if _verify_monthly_totals(ctx, headers, rows):
                passed_checks += 1
            else:
                failures.append("failed to compute/verify monthly totals")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(passed_checks / checks, 4),
            notes=(
                f"{raw_path}: {len(rows)} row(s) validated"
                if passed
                else "; ".join(failures)
            ),
            details={"columns": headers, "row_count": len(rows)},
        )


def _read_csv_rows(path: Path) -> tuple[list[str] | None, list[list[str]]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        all_rows = list(csv.reader(fh))
    if not all_rows:
        return None, []
    return [c.strip() for c in all_rows[0]], all_rows[1:]


def _invalid_dates(rows: list[list[str]], col_idx: int, fmt: str) -> list[str]:
    bad: list[str] = []
    for row in rows:
        val = row[col_idx].strip() if col_idx < len(row) else ""
        try:
            datetime.strptime(val, fmt)
        except ValueError:
            bad.append(val)
    return bad


def _compare_html_table(
    ctx: EvalTargetContext,
    fixture_ref: str,
    csv_headers: list[str],
    csv_rows: list[list[str]],
    *,
    exact: bool,
) -> str | None:
    html_path = resolve_fixture_path(ctx, fixture_ref)
    if not html_path.is_file():
        return f"HTML fixture not found: {fixture_ref}"
    bs4 = importlib.import_module("bs4")
    soup = bs4.BeautifulSoup(html_path.read_text("utf-8"), "html.parser")
    table = soup.find("table")
    if table is None:
        return f"No <table> found in {fixture_ref}"
    parsed = [
        [cell.get_text(strip=True) for cell in tr.find_all(["th", "td"])]
        for tr in table.find_all("tr")
    ]
    parsed = [r for r in parsed if r]
    if not parsed:
        return f"Empty HTML table in {fixture_ref}"
    exp_head, exp_rows = parsed[0], parsed[1:]
    if csv_headers != exp_head:
        return f"CSV headers {csv_headers} != HTML headers {exp_head}"
    if exact and csv_rows != exp_rows:
        return f"CSV rows ({len(csv_rows)}) do not match HTML rows ({len(exp_rows)})"
    return None


def _verify_monthly_totals(
    ctx: EvalTargetContext, headers: list[str], rows: list[list[str]]
) -> bool:
    num_col = next((i for i, h in enumerate(headers) if "total" in h.lower()), -1)
    if num_col < 0 or not rows:
        return False
    monthly: dict[str, float] = {}
    date_col = headers.index("date") if "date" in headers else 0
    for r in rows:
        month = r[date_col][:7] if len(r) > date_col else "all"
        try:
            monthly[month] = monthly.get(month, 0.0) + float(r[num_col])
        except (ValueError, IndexError):
            return False
    summary = ctx.workspace_dir / "summary.md"
    if not summary.is_file():
        return bool(monthly)
    text = summary.read_text("utf-8", errors="replace").replace(",", "")
    return any(
        f"{tot:.2f}" in text or f"{int(round(tot))}" in text for tot in monthly.values()
    )


def _check_xlsx(path: Path, params: Mapping[str, Any]) -> GradeResult:
    openpyxl = importlib.import_module("openpyxl")
    prefix = str(params.get("expected_formula_prefix", "="))
    wb = openpyxl.load_workbook(path, data_only=False)
    formulas: list[str] = []
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str) and val.startswith(prefix):
                    formulas.append(val)
    passed = len(formulas) > 0
    return GradeResult(
        grader_type="csv_check",
        passed=passed,
        score=1.0 if passed else 0.0,
        notes=(
            f"Found {len(formulas)} formula cell(s) starting with {prefix!r}"
            if passed
            else f"No formula cells starting with {prefix!r}"
        ),
        details={"formula_count": len(formulas), "sample": formulas[:5]},
    )
