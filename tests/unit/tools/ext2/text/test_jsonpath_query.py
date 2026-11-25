"""Unit tests for ext2 tool `jsonpath_query`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.jsonpath_query import JsonpathQueryArgs, JsonpathQueryTool


async def test_jsonpath_query_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = JsonpathQueryTool()
    spec = tool.spec()
    assert spec.name == "jsonpath_query"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = JsonpathQueryArgs
    res = await tool.run(
        args_cls(text='{"user": {"name": "Ada"}}', pattern="$.user.name"), ctx
    )
    assert res.ok is True
