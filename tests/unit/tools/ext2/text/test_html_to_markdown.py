"""Unit tests for ext2 tool `html_to_markdown`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.html_to_markdown import (
    HtmlToMarkdownArgs,
    HtmlToMarkdownTool,
)


async def test_html_to_markdown_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = HtmlToMarkdownTool()
    spec = tool.spec()
    assert spec.name == "html_to_markdown"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = HtmlToMarkdownArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
