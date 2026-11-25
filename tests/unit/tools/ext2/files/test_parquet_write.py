"""Unit tests for ext2 tool `parquet_write`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.parquet_write import ParquetWriteArgs, ParquetWriteTool


async def test_parquet_write_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ParquetWriteTool()
    spec = tool.spec()
    assert spec.name == "parquet_write"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ParquetWriteArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
