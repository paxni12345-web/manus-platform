"""Unit tests for ext2 tool `dependency_audit`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.dependency_audit import (
    DependencyAuditArgs,
    DependencyAuditTool,
)


async def test_dependency_audit_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = DependencyAuditTool()
    spec = tool.spec()
    assert spec.name == "dependency_audit"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = DependencyAuditArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
