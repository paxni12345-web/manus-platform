"""Unit tests for ext2 tool `license_scan`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.devtools.license_scan import LicenseScanArgs, LicenseScanTool


async def test_license_scan_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = LicenseScanTool()
    spec = tool.spec()
    assert spec.name == "license_scan"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = LicenseScanArgs
    res = await tool.run(args_cls(source="def f(x):\n    return x + 1\n"), ctx)
    assert res.ok is True
