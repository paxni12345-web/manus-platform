"""Unit tests for ext2 tool `code_complexity`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.code_complexity import (
    CodeComplexityArgs,
    CodeComplexityTool,
)


async def test_code_complexity_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CodeComplexityTool()
    spec = tool.spec()
    assert spec.name == "code_complexity"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CodeComplexityArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
