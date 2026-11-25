"""Unit tests for ext2 tool `robots_check`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.web.robots_check import RobotsCheckArgs, RobotsCheckTool


async def test_robots_check_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = RobotsCheckTool()
    spec = tool.spec()
    assert spec.name == "robots_check"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = RobotsCheckArgs
    res = await tool.run(
        args_cls(
            url="https://example.com",
            html_content='<html><title>Ok</title><a href="/a">a</a></html>',
        ),
        ctx,
    )
    assert res.ok is True
    blocked = await tool.run(args_cls(url="http://127.0.0.1/admin"), ctx)
    assert blocked.ok is False
