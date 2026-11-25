"""Unit tests for ext2 tool `git_diff_summary`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.git_diff_summary import (
    GitDiffSummaryArgs,
    GitDiffSummaryTool,
)


async def test_git_diff_summary_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = GitDiffSummaryTool()
    spec = tool.spec()
    assert spec.name == "git_diff_summary"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = GitDiffSummaryArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
