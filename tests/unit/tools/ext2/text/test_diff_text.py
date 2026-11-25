"""Unit tests for ext2 tool `diff_text`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.diff_text import DiffTextArgs, DiffTextTool


async def test_diff_text_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = DiffTextTool()
    spec = tool.spec()
    assert spec.name == "diff_text"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = DiffTextArgs
    res = await tool.run(args_cls(text='{"a": 1}', secondary_text='{"a": 2}'), ctx)
    assert res.ok is True
