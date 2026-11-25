"""Unit tests for ext2 tool `code_test_run`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.code_test_run import CodeTestRunArgs, CodeTestRunTool


async def test_code_test_run_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CodeTestRunTool()
    spec = tool.spec()
    assert spec.name == "code_test_run"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CodeTestRunArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
