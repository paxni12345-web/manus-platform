"""Unit tests for ext2 tool `sqlite_query`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.sqlite_query import SqliteQueryArgs, SqliteQueryTool


async def test_sqlite_query_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = SqliteQueryTool()
    spec = tool.spec()
    assert spec.name == "sqlite_query"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = SqliteQueryArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
