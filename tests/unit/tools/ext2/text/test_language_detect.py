"""Unit tests for ext2 tool `language_detect`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.language_detect import (
    LanguageDetectArgs,
    LanguageDetectTool,
)


async def test_language_detect_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = LanguageDetectTool()
    spec = tool.spec()
    assert spec.name == "language_detect"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = LanguageDetectArgs
    res = await tool.run(args_cls(text="สวัสดี Iris platform\nline 2"), ctx)
    assert res.ok is True
