"""Unit tests for ext2 tool `regex_extract`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.regex_extract import RegexExtractArgs, RegexExtractTool


async def test_regex_extract_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = RegexExtractTool()
    spec = tool.spec()
    assert spec.name == "regex_extract"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = RegexExtractArgs
    res = await tool.run(args_cls(text="id=42", pattern=r"id=(?P<id>\d+)"), ctx)
    assert res.ok is True
    bad = await tool.run(args_cls(text="abc", pattern=""), ctx)
    assert bad.ok is False
