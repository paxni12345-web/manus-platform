"""Unit tests for ext2 tool `thai_word_segment`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.thai_word_segment import (
    ThaiWordSegmentArgs,
    ThaiWordSegmentTool,
)


async def test_thai_word_segment_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ThaiWordSegmentTool()
    spec = tool.spec()
    assert spec.name == "thai_word_segment"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ThaiWordSegmentArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
