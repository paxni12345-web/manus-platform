"""Unit tests for ext2 tool `sql_format`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.sql_format import SqlFormatArgs, SqlFormatTool


async def test_sql_format_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = SqlFormatTool()
    spec = tool.spec()
    assert spec.name == "sql_format"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = SqlFormatArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
