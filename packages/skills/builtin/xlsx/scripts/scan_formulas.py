"""Scan all worksheets in an .xlsx workbook for Excel formula errors.

Callers: Builtin xlsx skill and unit tests.
Constraints: Detects #REF!, #DIV/0!, #VALUE!, #NAME?, #N/A, #NUM!, #NULL!; <= 280 LOC.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Final

import openpyxl  # type: ignore[import-untyped]

EXCEL_ERRORS: Final[frozenset[str]] = frozenset(
    {"#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!"}
)


def scan_formulas(xlsx_path: Path) -> dict[str, Any]:
    """Scan all cells across all sheets in xlsx_path for Excel error literals."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"XLSX file not found: {xlsx_path}")

    wb = openpyxl.load_workbook(xlsx_path, data_only=False, read_only=True)
    findings: list[dict[str, str]] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for row in ws.iter_rows():
                for cell in row:
                    val = cell.value
                    if isinstance(val, str):
                        upper = val.strip().upper()
                        if any(err in upper for err in EXCEL_ERRORS):
                            findings.append(
                                {
                                    "sheet": sheet_name,
                                    "cell": str(cell.coordinate),
                                    "value": val,
                                }
                            )
    finally:
        wb.close()

    return {
        "file": str(xlsx_path),
        "error_count": len(findings),
        "errors": findings,
        "ok": len(findings) == 0,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint printing JSON scan report."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("Usage: scan_formulas.py <workbook.xlsx>", file=sys.stderr)
        return 2
    report = scan_formulas(Path(args[0]))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
