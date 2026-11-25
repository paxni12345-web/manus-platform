"""Unit tests for ext2 tool `excel_read_range`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.excel_read_range import (
    ExcelReadRangeArgs,
    ExcelReadRangeTool,
)


async def test_excel_read_range_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ExcelReadRangeTool()
    spec = tool.spec()
    assert spec.name == "excel_read_range"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ExcelReadRangeArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
