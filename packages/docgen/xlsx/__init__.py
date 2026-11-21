"""XLSX workbook generation, safe formulas, formatting, charts, and validation.

Callers: packages/docgen/__init__.py, packages/tools/xlsx_create.
Constraints: Uses openpyxl; enforces formula function allowlist.
"""

from __future__ import annotations

from packages.docgen.xlsx.builder import SheetSpec, WorkbookBuilder, WorkbookSpec
from packages.docgen.xlsx.charts import XlsxChartSpec, add_xlsx_chart
from packages.docgen.xlsx.formatting import (
    NUMBER_FORMATS,
    apply_conditional_highlight,
    apply_number_format,
    freeze_panes,
    style_header_row,
)
from packages.docgen.xlsx.formulas import (
    ALLOWED_FORMULA_FUNCTIONS,
    UnsafeFormulaError,
    build_formula,
    validate_formula,
)
from packages.docgen.xlsx.validator import (
    FORMULA_ERROR_TOKENS,
    WorkbookValidationResult,
    scan_formula_errors,
    validate_xlsx_file,
)

__all__ = [
    "ALLOWED_FORMULA_FUNCTIONS",
    "FORMULA_ERROR_TOKENS",
    "NUMBER_FORMATS",
    "SheetSpec",
    "UnsafeFormulaError",
    "WorkbookBuilder",
    "WorkbookSpec",
    "WorkbookValidationResult",
    "XlsxChartSpec",
    "add_xlsx_chart",
    "apply_conditional_highlight",
    "apply_number_format",
    "build_formula",
    "freeze_panes",
    "scan_formula_errors",
    "style_header_row",
    "validate_formula",
    "validate_xlsx_file",
]
