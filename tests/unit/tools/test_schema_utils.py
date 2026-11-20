"""Unit tests for `packages.tools.schema_utils`.

Callers: Pytest B09 unit test suite.
Constraints: Tests ref inlining, ToolSpec generation, and field-level error hints.
"""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel
from packages.tools.errors import ToolArgumentError
from packages.tools.schema_utils import (
    build_tool_spec,
    model_to_json_schema,
    validate_args,
    validate_raw_json_args,
)


class _NestedRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: int = Field(ge=1)
    end: int = Field(ge=1)


class _SampleArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)
    mode: Literal["read", "write"] = "read"
    lines: _NestedRange | None = None


def test_model_to_json_schema_inlines_defs_and_builds_spec() -> None:
    schema = model_to_json_schema(_SampleArgs, inline_refs=True)
    assert "$defs" not in schema
    assert schema["type"] == "object"
    assert "path" in schema["properties"]

    spec = build_tool_spec(
        "sample_tool",
        "Sample description",
        _SampleArgs,
        risk=RiskLevel.medium,
        timeout_s=45,
        read_only=True,
    )
    assert spec.name == "sample_tool"
    assert spec.risk == RiskLevel.medium
    assert spec.timeout_s == 45
    assert spec.read_only is True


def test_validate_args_reports_field_and_actionable_hints() -> None:
    valid = validate_args(
        _SampleArgs, {"path": "foo.txt", "lines": {"start": 1, "end": 5}}
    )
    assert valid.path == "foo.txt"
    assert valid.lines is not None and valid.lines.end == 5

    with pytest.raises(ToolArgumentError) as missing_exc:
        validate_args(_SampleArgs, {}, tool_name="sample_tool")
    assert missing_exc.value.details.get("field") == "path"
    assert "Required parameters: path" in str(missing_exc.value.hint)

    with pytest.raises(ToolArgumentError) as extra_exc:
        validate_args(
            _SampleArgs,
            {"path": "a.py", "bogus": 1},
            tool_name="sample_tool",
        )
    assert "Allowed parameters:" in str(extra_exc.value.hint)

    raw_schema = {
        "type": "object",
        "required": ["count"],
        "additionalProperties": False,
        "properties": {"count": {"type": "integer"}},
    }
    with pytest.raises(ToolArgumentError, match="expected integer"):
        validate_raw_json_args(raw_schema, {"count": True}, tool_name="raw_tool")
