"""Unit tests for ext2 tool `python_run`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.python_run import PythonRunArgs, PythonRunTool


async def test_python_run_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PythonRunTool()
    spec = tool.spec()
    assert spec.name == "python_run"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PythonRunArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
