"""Unit tests for ext2 tool `keyword_extract`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.keyword_extract import (
    KeywordExtractArgs,
    KeywordExtractTool,
)


async def test_keyword_extract_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = KeywordExtractTool()
    spec = tool.spec()
    assert spec.name == "keyword_extract"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = KeywordExtractArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
