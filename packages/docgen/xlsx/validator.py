"""XLSX validator: LibreOffice headless recalculation and formula error scan.

Callers: docgen/xlsx/__init__.py, packages/tools/xlsx_create.
Constraints: Scans for #REF!, #DIV/0!, #NAME?, #VALUE!, #N/A, #NUM!, #NULL!.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from openpyxl import load_workbook  # type: ignore[import-untyped]

FORMULA_ERROR_TOKENS: Final[tuple[str, ...]] = (
    "#REF!",
    "#DIV/0!",
    "#NAME?",
    "#VALUE!",
    "#N/A",
    "#NUM!",
    "#NULL!",
)

SubprocessRunner = Callable[..., subprocess.CompletedProcess[bytes]]


@dataclass(frozen=True, slots=True)
class FormulaErrorFinding:
    """Single Excel formula error found in a workbook cell."""

    sheet: str
    cell: str
    value: str


@dataclass(slots=True)
class WorkbookValidationResult:
    """Result of recalculating and scanning an .xlsx workbook."""

    ok: bool
    recalculated: bool = False
    findings: list[FormulaErrorFinding] = field(default_factory=list)
    warning: str | None = None


def scan_formula_errors(xlsx_path: Path) -> list[FormulaErrorFinding]:
    """Scan all cells in xlsx_path (data_only=True) for Excel error tokens."""
    wb = load_workbook(xlsx_path, data_only=True)
    findings: list[FormulaErrorFinding] = []
    try:
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    val = cell.value
                    if isinstance(val, str) and any(
                        tok in val for tok in FORMULA_ERROR_TOKENS
                    ):
                        findings.append(
                            FormulaErrorFinding(
                                sheet=ws.title,
                                cell=cell.coordinate,
                                value=val,
                            )
                        )
    finally:
        wb.close()
    return findings


def validate_xlsx_file(
    xlsx_path: Path,
    *,
    work_dir: Path | None = None,
    timeout_s: int = 60,
    runner: SubprocessRunner | None = None,
) -> WorkbookValidationResult:
    """Recalculate xlsx_path via LibreOffice headless and scan for formula errors."""
    if not xlsx_path.is_file():
        return WorkbookValidationResult(
            ok=False, warning=f"Workbook not found: {xlsx_path}"
        )

    out_dir = work_dir or xlsx_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    run_fn: SubprocessRunner = runner or subprocess.run

    recalculated = False
    target_path = xlsx_path
    warning: str | None = None

    try:
        res = run_fn(
            [
                "libreoffice",
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(out_dir),
                str(xlsx_path),
            ],
            capture_output=True,
            timeout=timeout_s,
            check=False,
        )
        candidate = out_dir / xlsx_path.name
        if res.returncode == 0 and candidate.is_file():
            recalculated = True
            target_path = candidate
        else:
            warning = "LibreOffice recalculation unavailable; scanned uncached values."
    except (OSError, subprocess.TimeoutExpired) as exc:
        warning = f"LibreOffice recalculation skipped: {exc}"

    findings = scan_formula_errors(target_path)
    return WorkbookValidationResult(
        ok=len(findings) == 0,
        recalculated=recalculated,
        findings=findings,
        warning=warning,
    )
