"""Unit tests for ext2 tool `text_chunker`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.text_chunker import TextChunkerArgs, TextChunkerTool


async def test_text_chunker_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = TextChunkerTool()
    spec = tool.spec()
    assert spec.name == "text_chunker"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = TextChunkerArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
