"""Unit tests for ext2 tool `pdf_ocr`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.pdf_ocr import PdfOcrArgs, PdfOcrTool


async def test_pdf_ocr_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PdfOcrTool()
    spec = tool.spec()
    assert spec.name == "pdf_ocr"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PdfOcrArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
