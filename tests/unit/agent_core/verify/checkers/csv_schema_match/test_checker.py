"""Unit tests for csv_schema_match checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.csv_schema_match.checker import (
    CsvSchemaMatchChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_csv",
        text="CSV schema match",
        checker="csv_schema_match",
        params=params,
    )


@pytest.mark.unit
async def test_csv_schema_match_passes_valid_and_thai_csv(tmp_path: Path) -> None:
    checker = CsvSchemaMatchChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "csv_schema_match"

    p1 = tmp_path / "sales.csv"
    p1.write_text("id,item,qty,price\n1,กาแฟ,10,120.5\n2,ชา,5,80.0\n", encoding="utf-8")

    res1 = await checker.check(
        _criterion(
            {
                "path": "sales.csv",
                "required_columns": ["id", "item", "qty", "price"],
                "column_types": {"id": "int", "qty": "int", "price": "float"},
                "min_rows": 2,
            }
        ),
        [],
        workspace_root=tmp_path,
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion({"path": "sales.csv", "columns": ["id", "item", "qty", "price"]}),
        [],
        workspace_root=tmp_path,
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_csv_schema_match_fails_ragged_row_and_type_error(tmp_path: Path) -> None:
    checker = CsvSchemaMatchChecker()

    ragged = tmp_path / "ragged.csv"
    ragged.write_text("a,b,c\n1,2,3\n4,5\n", encoding="utf-8")
    res_ragged = await checker.check(
        _criterion({"path": "ragged.csv"}), [], workspace_root=tmp_path
    )
    assert res_ragged.outcome == CheckOutcome.fail
    assert res_ragged.location == "ragged.csv:row:3"

    bad_type = tmp_path / "bad_type.csv"
    bad_type.write_text("name,age\nสมชาย,twenty\n", encoding="utf-8")
    res_type = await checker.check(
        _criterion({"path": "bad_type.csv", "column_types": {"age": "int"}}),
        [],
        workspace_root=tmp_path,
    )
    assert res_type.outcome == CheckOutcome.fail
    assert res_type.location == "bad_type.csv:row:2:col:age"
