"""Unit tests for ext2 tool `entropy_check`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.entropy_check import (
    EntropyCheckArgs,
    EntropyCheckTool,
)


async def test_entropy_check_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = EntropyCheckTool()
    spec = tool.spec()
    assert spec.name == "entropy_check"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = EntropyCheckArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
