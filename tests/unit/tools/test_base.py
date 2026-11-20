"""Unit tests for `packages.tools.base`.

Callers: Pytest B09 unit test suite.
Constraints: Tests abstract Tool contract, properties, validation, and ToolContext.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field

from packages.contracts.common import StepId, TaskId
from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.schema_utils import build_tool_spec


class _EchoArgs(BaseModel):
    message: str = Field(min_length=1)


class _MissingSpecTool(Tool):
    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True)


class _EchoTool(Tool):
    args_model = _EchoArgs

    def spec(self) -> ToolSpec:
        return build_tool_spec(
            "echo",
            "Echo message",
            _EchoArgs,
            risk=RiskLevel.low,
            timeout_s=15,
            read_only=True,
        )

    async def run(self, args: _EchoArgs, ctx: ToolContext) -> ToolResult:
        return ToolResult(ok=True, output=f"{ctx.resolved_task_id}:{args.message}")


def test_tool_subclass_requires_abstract_spec() -> None:
    with pytest.raises(TypeError, match="spec"):
        _MissingSpecTool()  # type: ignore[abstract]


def test_tool_properties_and_argument_validation(tmp_path: Path) -> None:
    tool = _EchoTool()
    assert tool.name == "echo"
    assert tool.risk == RiskLevel.low
    assert tool.timeout_s == 15
    assert tool.read_only is True

    parsed = tool.validate_args({"message": "hi"})
    assert isinstance(parsed, _EchoArgs)
    assert parsed.message == "hi"

    with pytest.raises(ToolArgumentError):
        tool.validate_args({"message": ""})

    ctx = ToolContext(task_id="task-1", step_id="step-1", workspace_dir=tmp_path)
    assert ctx.resolved_task_id == TaskId("task-1")
    assert ctx.resolved_step_id == StepId("step-1")
    assert ctx.workspace_path == tmp_path

    cloned = ctx.with_step("step-2")
    assert cloned.resolved_step_id == StepId("step-2")
    assert ctx.resolved_step_id == StepId("step-1")


@pytest.mark.asyncio
async def test_concrete_tool_run_executes_with_context() -> None:
    tool = _EchoTool()
    ctx = ToolContext(task_id="task-9")
    res = await tool.run(tool.validate_args({"message": "ok"}), ctx)
    assert res.ok is True
    assert res.output == "task-9:ok"
