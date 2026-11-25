"""Unit tests for ext2 tool `csv_profile`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.csv_profile import CsvProfileArgs, CsvProfileTool


async def test_csv_profile_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CsvProfileTool()
    spec = tool.spec()
    assert spec.name == "csv_profile"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CsvProfileArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
