"""Unit tests for ext2 tool `zip_create`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.zip_create import ZipCreateArgs, ZipCreateTool


async def test_zip_create_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ZipCreateTool()
    spec = tool.spec()
    assert spec.name == "zip_create"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ZipCreateArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
