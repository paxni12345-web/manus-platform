"""Unit tests for ext2 tool `pdf_extract_tables`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.pdf_extract_tables import (
    PdfExtractTablesArgs,
    PdfExtractTablesTool,
)


async def test_pdf_extract_tables_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PdfExtractTablesTool()
    spec = tool.spec()
    assert spec.name == "pdf_extract_tables"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PdfExtractTablesArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
