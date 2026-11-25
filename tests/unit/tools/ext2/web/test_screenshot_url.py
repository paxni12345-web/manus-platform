"""Unit tests for ext2 tool `screenshot_url`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.web.screenshot_url import ScreenshotUrlArgs, ScreenshotUrlTool


async def test_screenshot_url_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ScreenshotUrlTool()
    spec = tool.spec()
    assert spec.name == "screenshot_url"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ScreenshotUrlArgs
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
