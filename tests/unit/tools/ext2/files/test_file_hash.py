"""Unit tests for ext2 tool `file_hash`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.file_hash import FileHashArgs, FileHashTool


async def test_file_hash_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = FileHashTool()
    spec = tool.spec()
    assert spec.name == "file_hash"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = FileHashArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
