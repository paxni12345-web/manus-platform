"""Unit tests for ext2 tool `file_rename_pattern`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.file_rename_pattern import (
    FileRenamePatternArgs,
    FileRenamePatternTool,
)


async def test_file_rename_pattern_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = FileRenamePatternTool()
    spec = tool.spec()
    assert spec.name == "file_rename_pattern"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = FileRenamePatternArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
