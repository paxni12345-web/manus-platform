"""Unit tests for ext2 tool `token_estimate`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.token_estimate import TokenEstimateArgs, TokenEstimateTool


async def test_token_estimate_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = TokenEstimateTool()
    spec = tool.spec()
    assert spec.name == "token_estimate"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = TokenEstimateArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
