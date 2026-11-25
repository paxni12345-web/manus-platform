"""Unit tests for ext2 tool `pii_detect`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.pii_detect import PiiDetectArgs, PiiDetectTool


async def test_pii_detect_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PiiDetectTool()
    spec = tool.spec()
    assert spec.name == "pii_detect"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PiiDetectArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
