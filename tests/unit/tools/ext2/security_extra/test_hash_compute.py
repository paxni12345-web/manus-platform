"""Unit tests for ext2 tool `hash_compute`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.hash_compute import (
    HashComputeArgs,
    HashComputeTool,
)


async def test_hash_compute_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = HashComputeTool()
    spec = tool.spec()
    assert spec.name == "hash_compute"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = HashComputeArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
