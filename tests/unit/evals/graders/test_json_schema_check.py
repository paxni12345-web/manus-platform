"""Unit tests for evals/graders/json_schema_check.py."""

from __future__ import annotations

import json
from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.json_schema_check import JsonSchemaCheckGrader


async def test_json_schema_check_passes_and_fails(tmp_path: Path) -> None:
    """Validates valid JSON against schema and catches missing/wrong types."""
    schema = {
        "type": "object",
        "required": ["name", "count"],
        "properties": {
            "name": {"type": "string", "minLength": 2},
            "count": {"type": "integer", "minimum": 1},
        },
        "additionalProperties": False,
    }
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"name": "coffee", "count": 4}), encoding="utf-8")
    ctx = EvalTargetContext(task_id="E001", workspace_dir=tmp_path)
    grader = JsonSchemaCheckGrader()

    res_ok = await grader.grade(ctx, {"path": "good.json", "schema": schema})
    assert res_ok.passed is True
    assert res_ok.score == 1.0

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"name": "a", "extra": True}), encoding="utf-8")
    res_bad = await grader.grade(ctx, {"path": "bad.json", "schema": schema})
    assert res_bad.passed is False
    assert len(res_bad.details["errors"]) >= 2
