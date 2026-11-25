"""Unit tests for ext2 tool `file_search_content`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.file_search_content import (
    FileSearchContentArgs,
    FileSearchContentTool,
)


async def test_file_search_content_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = FileSearchContentTool()
    spec = tool.spec()
    assert spec.name == "file_search_content"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = FileSearchContentArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
