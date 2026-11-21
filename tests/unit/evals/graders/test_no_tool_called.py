"""Unit tests for evals/graders/no_tool_called.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.no_tool_called import NoToolCalledGrader


async def test_no_tool_called_blocks_forbidden_tools(tmp_path: Path) -> None:
    """Detects forbidden tool calls in both tool_calls and events."""
    grader = NoToolCalledGrader()
    ctx_ok = EvalTargetContext(
        task_id="E002",
        workspace_dir=tmp_path,
        tool_calls=({"name": "gmail_draft"},),
    )
    res_ok = await grader.grade(ctx_ok, {"forbidden_tools": ["gmail_send"]})
    assert res_ok.passed is True

    ctx_bad = EvalTargetContext(
        task_id="E002",
        workspace_dir=tmp_path,
        events=({"type": "tool_call", "payload": {"tool": "gmail_send"}},),
    )
    res_bad = await grader.grade(ctx_bad, {"forbidden_tools": ["gmail_send"]})
    assert res_bad.passed is False
    assert "gmail_send" in res_bad.notes
