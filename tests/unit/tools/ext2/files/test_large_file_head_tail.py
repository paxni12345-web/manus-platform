"""Unit tests for ext2 tool `large_file_head_tail`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.large_file_head_tail import (
    LargeFileHeadTailArgs,
    LargeFileHeadTailTool,
)


async def test_large_file_head_tail_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = LargeFileHeadTailTool()
    spec = tool.spec()
    assert spec.name == "large_file_head_tail"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = LargeFileHeadTailArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
