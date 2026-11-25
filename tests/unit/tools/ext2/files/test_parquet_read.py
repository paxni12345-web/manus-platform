"""Unit tests for ext2 tool `parquet_read`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.parquet_read import ParquetReadArgs, ParquetReadTool


async def test_parquet_read_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ParquetReadTool()
    spec = tool.spec()
    assert spec.name == "parquet_read"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ParquetReadArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
