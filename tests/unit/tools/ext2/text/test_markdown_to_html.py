"""Unit tests for ext2 tool `markdown_to_html`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.markdown_to_html import (
    MarkdownToHtmlArgs,
    MarkdownToHtmlTool,
)


async def test_markdown_to_html_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = MarkdownToHtmlTool()
    spec = tool.spec()
    assert spec.name == "markdown_to_html"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = MarkdownToHtmlArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
