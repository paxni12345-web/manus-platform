"""Unit tests for packages/tools/pdf_create/tool.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.pdf_create import PdfCreateArgs, PdfCreateTool


@pytest.mark.asyncio
async def test_pdf_create_builds_pdf_and_reports_page_count_and_fonts(
    tmp_path: Path,
) -> None:
    tool = PdfCreateTool()
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    args = PdfCreateArgs(
        path="docs/report.pdf",
        template="report",
        spec={
            "title": "Thai Report",
            "cover": True,
            "subtitle": "2026",
            "sections": [{"heading": "Overview", "body": "รายงานภาษาไทย"}],
        },
    )
    res = await tool.run(args, ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert res.output["page_count"] == 2
    assert "Helvetica" in res.output["fonts"]
    assert (tmp_path / "docs/report.pdf").is_file()
