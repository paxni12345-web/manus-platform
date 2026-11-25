"""Unit tests for ext2 tool `http_fetch_safe`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.web.http_fetch_safe import HttpFetchSafeArgs, HttpFetchSafeTool


async def test_http_fetch_safe_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = HttpFetchSafeTool()
    spec = tool.spec()
    assert spec.name == "http_fetch_safe"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = HttpFetchSafeArgs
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
