"""Unit tests for xlsx_formulas_no_errors checker."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook  # type: ignore[import-untyped]

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.xlsx_formulas_no_errors.checker import (
    XlsxFormulasNoErrorsChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_xlsx",
        text="XLSX has no formula errors",
        checker="xlsx_formulas_no_errors",
        params=params,
    )


@pytest.mark.unit
async def test_xlsx_passes_clean_workbook_and_thai_sheet(tmp_path: Path) -> None:
    checker = XlsxFormulasNoErrorsChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "xlsx_formulas_no_errors"

    p1 = tmp_path / "budget.xlsx"
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "งบประมาณ"
    ws["A1"] = 100
    ws["A2"] = 250
    ws["A3"] = "=SUM(A1:A2)"
    wb.save(str(p1))

    res1 = await checker.check(
        _criterion({"path": "budget.xlsx", "require_formulas": True}),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"path": "budget.xlsx"}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_xlsx_fails_ref_error_and_div_zero(tmp_path: Path) -> None:
    checker = XlsxFormulasNoErrorsChecker()

    p_ref = tmp_path / "ref_err.xlsx"
    wb1 = Workbook()
    ws1 = wb1.active
    assert ws1 is not None
    ws1["B2"] = "#REF!"
    wb1.save(str(p_ref))

    res1 = await checker.check(
        _criterion({"path": "ref_err.xlsx"}), [], workspace_root=tmp_path
    )
    assert res1.outcome == CheckOutcome.fail
    assert res1.location == "ref_err.xlsx:Sheet!B2"

    p_div = tmp_path / "div_err.xlsx"
    wb2 = Workbook()
    ws2 = wb2.active
    assert ws2 is not None
    ws2["A1"] = 10
    ws2["A2"] = 0
    ws2["A3"] = "=A1/A2"
    wb2.save(str(p_div))

    res2 = await checker.check(
        _criterion({"path": "div_err.xlsx"}), [], workspace_root=tmp_path
    )
    assert res2.outcome == CheckOutcome.fail
    assert res2.location == "div_err.xlsx:Sheet!A3"
