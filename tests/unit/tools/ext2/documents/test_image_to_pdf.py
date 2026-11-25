"""Unit tests for ext2 tool `image_to_pdf`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.image_to_pdf import ImageToPdfArgs, ImageToPdfTool


async def test_image_to_pdf_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ImageToPdfTool()
    spec = tool.spec()
    assert spec.name == "image_to_pdf"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ImageToPdfArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
