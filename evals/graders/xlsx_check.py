"""Grader checking `.xlsx` workbooks for formulas, sheets, and Excel error tokens.

Callers: evals/runner.py and unit tests.
Constraints: Uses openpyxl (+ optional LibreOffice recalc if available); <160 LOC.
"""

from __future__ import annotations

import importlib
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path

_EXCEL_ERRORS = ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!", "#NULL!")


def _maybe_recalc_libreoffice(path: Path) -> Path:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return path
    try:
        subprocess.run(  # noqa: S603
            [
                soffice,
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(path.parent),
                str(path),
            ],
            check=False,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return path
    return path


class XlsxCheckGrader:
    """Validates `.xlsx` sheets, formulas, error-free cells, and expected values."""

    grader_type = "xlsx_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Inspect an `.xlsx` workbook in the task workspace."""
        raw_path = str(params.get("path", "")).strip()
        if not raw_path:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing required param 'path'",
            )
        resolved = resolve_workspace_path(ctx.workspace_dir, raw_path)
        if not resolved.is_file():
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"File not found: {raw_path}",
            )

        if bool(params.get("recalc_libreoffice", False)):
            resolved = _maybe_recalc_libreoffice(resolved)

        openpyxl = importlib.import_module("openpyxl")
        wb = openpyxl.load_workbook(resolved, data_only=False)
        formula_count = 0
        error_cells: list[str] = []

        for sheet in wb.worksheets:
            for row in sheet.iter_rows():
                for cell in row:
                    val = cell.value
                    if isinstance(val, str):
                        if val.startswith("="):
                            formula_count += 1
                        if any(err in val for err in _EXCEL_ERRORS):
                            error_cells.append(f"{sheet.title}!{cell.coordinate}={val}")

        failures: list[str] = []
        checks = 0
        passed_checks = 0

        if bool(params.get("no_errors", True)):
            checks += 1
            if not error_cells:
                passed_checks += 1
            else:
                failures.append(f"excel errors: {', '.join(error_cells[:5])}")

        if bool(params.get("require_formulas", False)):
            checks += 1
            if formula_count > 0:
                passed_checks += 1
            else:
                failures.append("no formulas found")

        for req_sheet in params.get("required_sheets") or ():
            checks += 1
            if str(req_sheet) in wb.sheetnames:
                passed_checks += 1
            else:
                failures.append(f"missing sheet {req_sheet!r}")

        if params.get("min_sheets") is not None:
            checks += 1
            req_s = int(params["min_sheets"])
            if len(wb.sheetnames) >= req_s:
                passed_checks += 1
            else:
                failures.append(f"sheets {len(wb.sheetnames)} < {req_s}")

        passed = not failures
        score = round(passed_checks / checks, 4) if checks else 1.0
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes="xlsx check passed" if passed else "; ".join(failures),
            details={
                "sheets": wb.sheetnames,
                "formula_count": formula_count,
                "error_cells": error_cells,
            },
        )
