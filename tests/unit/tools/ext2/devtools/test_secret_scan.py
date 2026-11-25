"""Unit tests for ext2 tool `secret_scan`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.secret_scan import SecretScanArgs, SecretScanTool


async def test_secret_scan_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = SecretScanTool()
    spec = tool.spec()
    assert spec.name == "secret_scan"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = SecretScanArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
