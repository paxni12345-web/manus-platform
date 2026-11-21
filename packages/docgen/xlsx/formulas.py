"""Safe Excel formula builder with strict function allowlist and range checks.

Callers: docgen/xlsx/builder.py, packages/tools/xlsx_create.
Constraints: Blocks external-call/dangerous functions (WEBSERVICE, INDIRECT, etc.).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

ALLOWED_FORMULA_FUNCTIONS: Final[frozenset[str]] = frozenset(
    {
        "ABS",
        "AND",
        "AVERAGE",
        "AVERAGEIF",
        "CEILING",
        "CONCAT",
        "COUNT",
        "COUNTA",
        "COUNTIF",
        "DATE",
        "FLOOR",
        "IF",
        "IFERROR",
        "INDEX",
        "INT",
        "LEN",
        "LOWER",
        "MATCH",
        "MAX",
        "MEDIAN",
        "MIN",
        "MOD",
        "NOT",
        "OR",
        "POWER",
        "PRODUCT",
        "ROUND",
        "SQRT",
        "SUM",
        "SUMIF",
        "SUMIFS",
        "SUMPRODUCT",
        "TRIM",
        "UPPER",
        "VLOOKUP",
    }
)

_FUNC_CALL_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_.]*)\s*\(")
_RANGE_RE = re.compile(r"^\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?$")


class UnsafeFormulaError(ValueError):
    """Raised when an Excel formula uses a disallowed function or external ref."""


def validate_formula(formula: str) -> str:
    """Validate that formula only invokes allowlisted Excel functions."""
    stripped = formula.strip()
    if not stripped.startswith("="):
        raise UnsafeFormulaError("Excel formula must start with '='")
    if "!" in stripped and ("[" in stripped or "]" in stripped):
        raise UnsafeFormulaError("External workbook references are disallowed")

    for match in _FUNC_CALL_RE.finditer(stripped[1:]):
        func_name = match.group(1).upper()
        if func_name not in ALLOWED_FORMULA_FUNCTIONS:
            raise UnsafeFormulaError(
                f"Disallowed Excel function {func_name!r} in formula"
            )
    return stripped


def validate_range_ref(ref: str) -> str:
    """Validate an A1-style cell or range reference."""
    cleaned = ref.strip().upper()
    if not _RANGE_RE.match(cleaned):
        raise ValueError(f"Invalid Excel cell/range reference: {ref!r}")
    return cleaned


def build_formula(func: str, *args: str | int | float) -> str:
    """Safely construct and validate an Excel formula string."""
    upper_func = func.strip().upper()
    if upper_func not in ALLOWED_FORMULA_FUNCTIONS:
        raise UnsafeFormulaError(f"Disallowed Excel function: {upper_func!r}")
    formatted_args: list[str] = []
    for arg in args:
        if isinstance(arg, (int, float)):
            formatted_args.append(str(arg))
        else:
            formatted_args.append(str(arg).strip())
    formula = f"={upper_func}({','.join(formatted_args)})"
    return validate_formula(formula)


def build_range_formula(func: str, start_cell: str, end_cell: str) -> str:
    """Build a validated single-range formula such as =SUM(A2:A10)."""
    s = validate_range_ref(start_cell)
    e = validate_range_ref(end_cell)
    return build_formula(func, f"{s}:{e}")


def allowed_functions() -> Sequence[str]:
    """Return sorted list of allowlisted Excel function names."""
    return sorted(ALLOWED_FORMULA_FUNCTIONS)
