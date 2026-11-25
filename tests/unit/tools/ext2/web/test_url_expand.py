"""Unit tests for ext2 tool `url_expand`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.web.url_expand import UrlExpandArgs, UrlExpandTool


async def test_url_expand_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = UrlExpandTool()
    spec = tool.spec()
    assert spec.name == "url_expand"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = UrlExpandArgs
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
