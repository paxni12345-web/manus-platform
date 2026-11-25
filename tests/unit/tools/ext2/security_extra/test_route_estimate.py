"""Unit tests for ext2 tool `route_estimate`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.security_extra.route_estimate import (
    RouteEstimateArgs,
    RouteEstimateTool,
)


async def test_route_estimate_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = RouteEstimateTool()
    spec = tool.spec()
    assert spec.name == "route_estimate"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = RouteEstimateArgs
    res = await tool.run(args_cls(data="user@example.com 1234567890123"), ctx)
    assert res.ok is True
