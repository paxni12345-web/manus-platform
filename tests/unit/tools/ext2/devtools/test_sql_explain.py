"""Unit tests for ext2 tool `sql_explain`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.sql_explain import SqlExplainArgs, SqlExplainTool


async def test_sql_explain_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = SqlExplainTool()
    spec = tool.spec()
    assert spec.name == "sql_explain"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = SqlExplainArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
