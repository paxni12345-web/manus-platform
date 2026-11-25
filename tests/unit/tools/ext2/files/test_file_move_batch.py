"""Unit tests for ext2 tool `file_move_batch`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.file_move_batch import (
    FileMoveBatchArgs,
    FileMoveBatchTool,
)


async def test_file_move_batch_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = FileMoveBatchTool()
    spec = tool.spec()
    assert spec.name == "file_move_batch"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = FileMoveBatchArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
