"""Unit tests for ext2 tool `barcode_generate`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.media.barcode_generate import (
    BarcodeGenerateArgs,
    BarcodeGenerateTool,
)


async def test_barcode_generate_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = BarcodeGenerateTool()
    spec = tool.spec()
    assert spec.name == "barcode_generate"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = BarcodeGenerateArgs
    res = await tool.run(
        args_cls(input_path="clip.mp4", output_path="out.mp4", start_s=0.0, end_s=5.0),
        ctx,
    )
    assert res.ok is True
