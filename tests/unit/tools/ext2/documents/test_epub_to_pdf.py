"""Unit tests for ext2 tool `epub_to_pdf`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.epub_to_pdf import EpubToPdfArgs, EpubToPdfTool


async def test_epub_to_pdf_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = EpubToPdfTool()
    spec = tool.spec()
    assert spec.name == "epub_to_pdf"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = EpubToPdfArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
