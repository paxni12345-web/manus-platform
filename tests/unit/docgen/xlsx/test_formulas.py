"""Unit tests for packages/docgen/xlsx/formulas.py."""

from __future__ import annotations

import pytest

from packages.docgen.xlsx.formulas import (
    UnsafeFormulaError,
    build_formula,
    build_range_formula,
    validate_formula,
)


def test_safe_formulas_succeed() -> None:
    assert build_formula("sum", "A1:A10") == "=SUM(A1:A10)"
    assert build_range_formula("average", "b2", "b12") == "=AVERAGE(B2:B12)"
    assert validate_formula("=IF(A1>0, ROUND(A1,2), 0)") == "=IF(A1>0, ROUND(A1,2), 0)"


def test_dangerous_external_functions_are_blocked() -> None:
    for bad in (
        '=WEBSERVICE("http://evil.local")',
        '=HYPERLINK("http://evil.local","click")',
        '=INDIRECT("A1")',
        "=SUM([other.xlsx]Sheet1!A1:A5)",
    ):
        with pytest.raises(UnsafeFormulaError):
            validate_formula(bad)
