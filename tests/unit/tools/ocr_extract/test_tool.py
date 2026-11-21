"""Unit tests for packages/tools/ocr_extract/tool.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfWriter

from packages.contracts.common import new_task_id
from packages.tools.base import ToolContext
from packages.tools.ocr_extract import OcrExtractArgs, OcrExtractTool


@pytest.mark.asyncio
async def test_ocr_extract_thai_text_and_truncates_large_pdf(tmp_path: Path) -> None:
    pdf_path = tmp_path / "scan.pdf"
    writer = PdfWriter()
    for _ in range(5):
        writer.add_blank_page(width=595, height=842)
    with pdf_path.open("wb") as fh:
        writer.write(fh)

    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t10\t20\t100\t30\t95\tสวัสดี\n"
        "5\t1\t1\t1\t1\t2\t120\t20\t80\t30\t92\tครับ\n"
    ).encode()

    def fake_tess(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        assert "tha" in cmd
        return subprocess.CompletedProcess(cmd, 0, tsv, b"")

    tool = OcrExtractTool(runner=fake_tess)
    ctx = ToolContext(task_id=new_task_id(), workspace_dir=tmp_path)
    res = await tool.run(OcrExtractArgs(path="scan.pdf", lang="th", max_pages=2), ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert "สวัสดี ครับ" == res.output["text"]
    assert res.output["truncated"] is True
    assert res.output["pages_processed"] == 2
    assert res.output["total_pages"] == 5
