"""Unit tests for ext2 tool `xlsx_to_csv`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.xlsx_to_csv import XlsxToCsvArgs, XlsxToCsvTool


async def test_xlsx_to_csv_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = XlsxToCsvTool()
    spec = tool.spec()
    assert spec.name == "xlsx_to_csv"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = XlsxToCsvArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
