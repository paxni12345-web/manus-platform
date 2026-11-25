"""Unit tests for ext2 tool `json_lines_stream`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.files.json_lines_stream import (
    JsonLinesStreamArgs,
    JsonLinesStreamTool,
)


async def test_json_lines_stream_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = JsonLinesStreamTool()
    spec = tool.spec()
    assert spec.name == "json_lines_stream"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = JsonLinesStreamArgs
    res = await tool.run(args_cls(path=".", pattern="hello"), ctx)
    assert res.ok is True
