"""Unit tests for ext2 tool `csv_to_xlsx`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.documents.csv_to_xlsx import CsvToXlsxArgs, CsvToXlsxTool


async def test_csv_to_xlsx_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CsvToXlsxTool()
    spec = tool.spec()
    assert spec.name == "csv_to_xlsx"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CsvToXlsxArgs
    res = await tool.run(
        args_cls(input_path="in.csv", output_path="out.xlsx", text_content="a,b\n1,2"),
        ctx,
    )
    assert res.ok is True
