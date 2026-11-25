"""Unit tests for ext2 tool `archive_org_lookup`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.web.archive_org_lookup import (
    ArchiveOrgLookupArgs,
    ArchiveOrgLookupTool,
)


async def test_archive_org_lookup_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ArchiveOrgLookupTool()
    spec = tool.spec()
    assert spec.name == "archive_org_lookup"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ArchiveOrgLookupArgs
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
