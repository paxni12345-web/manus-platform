"""Unit tests for ext2 tool `zip_extract`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.zip_extract import ZipExtractArgs, ZipExtractTool


async def test_zip_extract_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ZipExtractTool()
    spec = tool.spec()
    assert spec.name == "zip_extract"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ZipExtractArgs
    res = await tool.run(args_cls(path="."), ctx)
    assert res.ok is True
