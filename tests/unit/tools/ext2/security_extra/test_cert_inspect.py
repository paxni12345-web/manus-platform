"""Unit tests for ext2 tool `cert_inspect`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.cert_inspect import (
    CertInspectArgs,
    CertInspectTool,
)


async def test_cert_inspect_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CertInspectTool()
    spec = tool.spec()
    assert spec.name == "cert_inspect"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CertInspectArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
