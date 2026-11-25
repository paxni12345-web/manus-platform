"""Unit tests for ext2 tool `whois_lookup`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.web.whois_lookup import WhoisLookupArgs, WhoisLookupTool


async def test_whois_lookup_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = WhoisLookupTool()
    spec = tool.spec()
    assert spec.name == "whois_lookup"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = WhoisLookupArgs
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
