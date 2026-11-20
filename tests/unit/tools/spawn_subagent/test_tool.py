"""Unit tests for packages/tools/spawn_subagent/tool.py (depth > 2, summary cap)."""

from __future__ import annotations

import pytest

from packages.contracts.common import FileId, TaskId
from packages.contracts.errors import ErrorCode
from packages.contracts.files import FileRef
from packages.contracts.tool import SubagentOutcome
from packages.tools.base import ToolContext
from packages.tools.spawn_subagent import (
    MAX_SUBAGENT_DEPTH,
    SpawnSubagentTool,
)


class _FakeSubagentPort:
    def __init__(self, outcome: SubagentOutcome) -> None:
        self.outcome = outcome
        self.calls: list[tuple[str, str, list[str] | None, int | None]] = []

    async def spawn(
        self,
        role: str,
        instruction: str,
        tools: list[str] | None,
        max_steps: int | None,
    ) -> SubagentOutcome:
        self.calls.append((role, instruction, tools, max_steps))
        return self.outcome


@pytest.mark.asyncio
async def test_spawn_subagent_rejects_depth_exceeding_limit() -> None:
    """Rejects subagent invocation when subagent_depth >= MAX_SUBAGENT_DEPTH (2)."""
    outcome = SubagentOutcome(subagent_id="sub_1", role="researcher", summary="Done")
    port = _FakeSubagentPort(outcome)
    tool = SpawnSubagentTool(subagent_port=port)
    args = tool.validate_args(
        {"role": "researcher", "instruction": "Find API docs", "max_steps": 10}
    )

    ctx_depth_ok = ToolContext(
        task_id="t_sub1", extra={"subagent_depth": MAX_SUBAGENT_DEPTH - 1}
    )
    ok_res = await tool.run(args, ctx_depth_ok)
    assert ok_res.ok is True
    assert len(port.calls) == 1

    ctx_too_deep = ToolContext(
        task_id="t_sub1", extra={"subagent_depth": MAX_SUBAGENT_DEPTH}
    )
    denied = await tool.run(args, ctx_too_deep)
    assert denied.ok is False
    assert denied.error is not None
    assert denied.error.code == ErrorCode.TOOL_POLICY_DENIED
    assert "depth" in denied.error.message.lower()
    assert len(port.calls) == 1


@pytest.mark.asyncio
async def test_spawn_subagent_truncates_summary_and_returns_summary_and_paths() -> None:
    """Caps long subagent summaries to max_summary_chars and returns summary + paths."""
    huge_summary = "Verified finding. " * 400
    artifact = FileRef(
        id=FileId("01HZZZZZZZZZZZZZZZZZZZZZZ1"),
        task_id=TaskId("01HZZZZZZZZZZZZZZZZZZZZZZ2"),
        path="reports/findings.md",
        mime="text/markdown",
        size=512,
        storage_key="tasks/t/files/reports/findings.md",
    )
    outcome = SubagentOutcome(
        subagent_id="sub_99",
        role="coder",
        ok=True,
        summary=huge_summary,
        artifacts=[artifact],
        steps_used=6,
    )
    port = _FakeSubagentPort(outcome)
    tool = SpawnSubagentTool(subagent_port=port, max_summary_chars=300)
    ctx = ToolContext(task_id="01HZZZZZZZZZZZZZZZZZZZZZZ2")
    res = await tool.run(
        tool.validate_args(
            {
                "role": "coder",
                "instruction": "Generate report",
                "tools": ["file_write"],
                "max_steps": 8,
            }
        ),
        ctx,
    )

    assert res.ok is True
    assert isinstance(res.output, dict)
    assert set(res.output.keys()) == {"subagent_id", "role", "summary", "paths"}
    assert len(res.output["summary"]) <= 300
    assert res.output["summary"].endswith("... [truncated]")
    assert res.output["paths"] == ["reports/findings.md"]
    assert len(res.artifacts) == 1
