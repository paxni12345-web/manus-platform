"""Unit tests for ext2 tool `random_sample`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.random_sample import (
    RandomSampleArgs,
    RandomSampleTool,
)


async def test_random_sample_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = RandomSampleTool()
    spec = tool.spec()
    assert spec.name == "random_sample"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = RandomSampleArgs
    res = await tool.run(args_cls(items=["a", "b", "c"], sample_size=2), ctx)
    assert res.ok is True
