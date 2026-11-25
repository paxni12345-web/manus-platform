"""Unit tests for ext2 tool `archive_list`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.archive_list import ArchiveListArgs, ArchiveListTool


async def test_archive_list_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ArchiveListTool()
    spec = tool.spec()
    assert spec.name == "archive_list"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ArchiveListArgs
    res = await tool.run(args_cls(path="."), ctx)
    assert res.ok is True
