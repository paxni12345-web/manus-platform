"""Unit tests for ext2 tool `tar_extract`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.tar_extract import TarExtractArgs, TarExtractTool


async def test_tar_extract_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = TarExtractTool()
    spec = tool.spec()
    assert spec.name == "tar_extract"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = TarExtractArgs
    res = await tool.run(args_cls(path="."), ctx)
    assert res.ok is True
