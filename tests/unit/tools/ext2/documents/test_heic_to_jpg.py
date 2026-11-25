"""Unit tests for ext2 tool `heic_to_jpg`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.heic_to_jpg import HeicToJpgArgs, HeicToJpgTool


async def test_heic_to_jpg_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = HeicToJpgTool()
    spec = tool.spec()
    assert spec.name == "heic_to_jpg"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = HeicToJpgArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
