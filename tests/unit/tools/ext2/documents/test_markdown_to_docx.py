"""Unit tests for ext2 tool `markdown_to_docx`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.markdown_to_docx import (
    MarkdownToDocxArgs,
    MarkdownToDocxTool,
)


async def test_markdown_to_docx_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = MarkdownToDocxTool()
    spec = tool.spec()
    assert spec.name == "markdown_to_docx"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = MarkdownToDocxArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
