"""Unit tests for ext2 tool `file_type_detect`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.file_type_detect import (
    FileTypeDetectArgs,
    FileTypeDetectTool,
)


async def test_file_type_detect_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = FileTypeDetectTool()
    spec = tool.spec()
    assert spec.name == "file_type_detect"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = FileTypeDetectArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
