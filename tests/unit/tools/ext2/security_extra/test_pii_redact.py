"""Unit tests for ext2 tool `pii_redact`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.pii_redact import PiiRedactArgs, PiiRedactTool


async def test_pii_redact_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PiiRedactTool()
    spec = tool.spec()
    assert spec.name == "pii_redact"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PiiRedactArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
