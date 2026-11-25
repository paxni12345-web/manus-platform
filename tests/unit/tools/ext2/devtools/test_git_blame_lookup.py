"""Unit tests for ext2 tool `git_blame_lookup`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.git_blame_lookup import (
    GitBlameLookupArgs,
    GitBlameLookupTool,
)


async def test_git_blame_lookup_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = GitBlameLookupTool()
    spec = tool.spec()
    assert spec.name == "git_blame_lookup"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = GitBlameLookupArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
