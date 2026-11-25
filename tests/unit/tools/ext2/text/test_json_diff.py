"""Unit tests for ext2 tool `json_diff`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.json_diff import JsonDiffArgs, JsonDiffTool


async def test_json_diff_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = JsonDiffTool()
    spec = tool.spec()
    assert spec.name == "json_diff"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = JsonDiffArgs
    res = await tool.run(args_cls(text='{"a": 1}', secondary_text='{"a": 2}'), ctx)
    assert res.ok is True
