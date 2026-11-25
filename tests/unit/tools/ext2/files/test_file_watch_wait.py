"""Unit tests for ext2 tool `file_watch_wait`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.file_watch_wait import (
    FileWatchWaitArgs,
    FileWatchWaitTool,
)


async def test_file_watch_wait_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = FileWatchWaitTool()
    spec = tool.spec()
    assert spec.name == "file_watch_wait"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = FileWatchWaitArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
