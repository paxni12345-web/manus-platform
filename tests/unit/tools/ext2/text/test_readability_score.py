"""Unit tests for ext2 tool `readability_score`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.readability_score import (
    ReadabilityScoreArgs,
    ReadabilityScoreTool,
)


async def test_readability_score_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ReadabilityScoreTool()
    spec = tool.spec()
    assert spec.name == "readability_score"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ReadabilityScoreArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
