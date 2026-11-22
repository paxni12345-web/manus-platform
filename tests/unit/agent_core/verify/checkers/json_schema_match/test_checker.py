"""Unit tests for json_schema_match checker."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.json_schema_match.checker import (
    JsonSchemaMatchChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_json",
        text="JSON schema match",
        checker="json_schema_match",
        params=params,
    )


@pytest.mark.unit
async def test_json_schema_match_passes_file_and_inline(tmp_path: Path) -> None:
    checker = JsonSchemaMatchChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "json_schema_match"

    schema: dict[str, object] = {
        "type": "object",
        "required": ["title", "items"],
        "properties": {
            "title": {"type": "string", "minLength": 1},
            "items": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["price"],
                    "properties": {"price": {"type": "number", "minimum": 0}},
                },
            },
        },
    }

    p = tmp_path / "out.json"
    p.write_text(
        '{"title": "รายงานกาแฟ", "items": [{"price": 99.5}]}', encoding="utf-8"
    )
    res1 = await checker.check(
        _criterion({"path": "out.json", "schema": schema}), [], workspace_root=tmp_path
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion(
            {"data": {"title": "OK", "items": [{"price": 10}]}, "schema": schema}
        ),
        [],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_json_schema_match_fails_invalid_json_and_schema_violation(
    tmp_path: Path,
) -> None:
    checker = JsonSchemaMatchChecker()

    bad = tmp_path / "broken.json"
    bad.write_text("{not valid json", encoding="utf-8")
    res_bad = await checker.check(
        _criterion({"path": "broken.json", "schema": {"type": "object"}}),
        [],
        workspace_root=tmp_path,
    )
    assert res_bad.outcome == CheckOutcome.fail
    assert res_bad.location == "broken.json"

    res_viol = await checker.check(
        _criterion(
            {
                "data": {"items": [{"price": -5}]},
                "schema": {
                    "type": "object",
                    "properties": {
                        "items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "price": {"type": "number", "minimum": 0}
                                },
                            },
                        }
                    },
                },
            }
        ),
        [],
    )
    assert res_viol.outcome == CheckOutcome.fail
    assert res_viol.location == "$.items[0].price"
