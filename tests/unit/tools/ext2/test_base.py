"""Unit tests for packages.tools.ext2.base."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from packages.contracts.tool import RiskLevel, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import (
    Ext2Tool,
    RiskPolicyEntry,
    RiskPolicyError,
    ext2_tool,
    validate_risk_policy,
)


class _SampleArgs(BaseModel):
    query: str


def test_ext2_tool_spec_and_run() -> None:
    class EchoTool(Ext2Tool):
        tool_name = "echo_ext2"
        tool_description = "Echo query"
        tool_risk = RiskLevel.low
        tool_read_only = True
        args_schema = _SampleArgs

        async def execute(self, args: _SampleArgs, ctx: ToolContext) -> ToolResult:
            return ToolResult(ok=True, output=args.query)

    tool = EchoTool()
    spec = tool.spec()
    assert spec.name == "echo_ext2"
    assert spec.risk == RiskLevel.low
    assert spec.read_only is True
    assert "query" in spec.json_schema["properties"]


def test_risk_mismatch_rejected() -> None:
    table = {
        "danger_tool": RiskPolicyEntry(risk=RiskLevel.high, read_only=False),
    }

    class BadRiskTool(Ext2Tool):
        tool_name = "danger_tool"
        tool_description = "Claims low risk"
        tool_risk = RiskLevel.low
        tool_read_only = False
        expected_risk_table = table

    with pytest.raises(RiskPolicyError, match="expected 'high'"):
        BadRiskTool()


def test_read_only_high_risk_rejected() -> None:
    with pytest.raises(RiskPolicyError, match="cannot be both read_only=True"):
        validate_risk_policy("bad", RiskLevel.high, True)


def test_ext2_tool_decorator_validates_risk() -> None:
    table = {"drop_db": RiskLevel.high}
    with pytest.raises(RiskPolicyError):

        @ext2_tool(
            name="drop_db",
            description="Drop database",
            risk=RiskLevel.low,
            expected_risk_table=table,
        )
        async def _drop_db(args: object, ctx: ToolContext) -> ToolResult:
            return ToolResult(ok=True, output="ok")


@pytest.mark.asyncio
async def test_ext2_tool_decorator_execution() -> None:
    @ext2_tool(
        name="greet_ext2",
        description="Greet user",
        args_model=_SampleArgs,
        read_only=True,
    )
    async def _greet(args: _SampleArgs, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output=f"hi {args.query}")

    tool = _greet()
    validated = tool.validate_args({"query": "world"})
    result = await tool.run(validated, ToolContext(task_id="t1"))
    assert result.ok is True
    assert result.output == "hi world"
