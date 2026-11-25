"""Unit tests for ext2 tool `unicode_clean`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.unicode_clean import UnicodeCleanArgs, UnicodeCleanTool


async def test_unicode_clean_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = UnicodeCleanTool()
    spec = tool.spec()
    assert spec.name == "unicode_clean"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = UnicodeCleanArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
