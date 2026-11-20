"""Unit tests for the file_read tool implementation.

Callers: pytest test runner (B10 tool test suite).
Constraints: Tests line ranges, traversal, PDF/DOCX/XLSX extract, ImageBlock, max_bytes.
"""

from __future__ import annotations

import base64
import importlib
import zipfile
from pathlib import Path
from typing import Any

import httpx
import pypdf
import pytest
from pydantic import ValidationError

from packages.contracts.common import new_step_id, new_task_id
from packages.contracts.errors import ErrorCode
from packages.sandbox.client import ToolServerClient
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.tools.base import ToolContext
from packages.tools.file_read import TOOL, FileReadArgs
from packages.tools.sandbox_binding import SandboxBinding

_PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _write_sample_docx(target: Path, text: str) -> None:
    try:
        docx_mod: Any = importlib.import_module("docx")
        doc = docx_mod.Document()
        doc.add_paragraph(text)
        doc.save(str(target))
    except ImportError:
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"
        )
        with zipfile.ZipFile(target, "w") as zf:
            zf.writestr("word/document.xml", xml)


def _write_sample_pdf(target: Path) -> None:
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with target.open("wb") as fh:
        writer.write(fh)


def _write_sample_xlsx(target: Path) -> None:
    openpyxl: Any = importlib.import_module("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Metrics"
    ws.append(["metric", "value"])
    ws.append(["latency_ms", 42])
    wb.save(target)


async def test_file_read_line_range_and_truncation(tmp_path: Path) -> None:
    sample = tmp_path / "src" / "app.py"
    sample.parent.mkdir(parents=True)
    sample.write_text(
        "\n".join(f"line_{i} = {i}" for i in range(1, 31)), encoding="utf-8"
    )

    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    task_id = new_task_id()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    try:
        ranged = await TOOL.run(
            FileReadArgs(path="src/app.py", start_line=5, end_line=7), ctx
        )
        assert ranged.ok is True
        assert isinstance(ranged.output, dict)
        assert ranged.output["content"] == "line_5 = 5\nline_6 = 6\nline_7 = 7"
        assert ranged.output["total_lines"] == 30

        big = tmp_path / "big.txt"
        big.write_text("X" * 5000, encoding="utf-8")
        trunc_res = await TOOL.run(FileReadArgs(path="big.txt", max_bytes=1024), ctx)
        assert trunc_res.ok is True
        assert isinstance(trunc_res.output, dict)
        assert trunc_res.output["truncated"] is True
        assert "hint" in trunc_res.output
        assert len(str(trunc_res.output["content"]).encode("utf-8")) <= 1024

        missing = await TOOL.run(FileReadArgs(path="nope.txt"), ctx)
        assert missing.ok is False
        assert missing.error is not None
        assert missing.error.code == ErrorCode.NOT_FOUND_FILE
    finally:
        await client.aclose()


def test_file_read_rejects_path_traversal() -> None:
    with pytest.raises(ValidationError):
        FileReadArgs(path="../etc/passwd")
    with pytest.raises(ValidationError):
        FileReadArgs(path="/etc/passwd")


async def test_file_read_extracts_documents_and_reads_images(tmp_path: Path) -> None:
    _write_sample_docx(tmp_path / "spec.docx", "Architecture Decision Record")
    _write_sample_xlsx(tmp_path / "data.xlsx")
    _write_sample_pdf(tmp_path / "blank.pdf")
    (tmp_path / "pixel.png").write_bytes(_PNG_1X1)

    app = create_toolserver_app(ToolServerConfig(workspace_root=tmp_path))
    client = ToolServerClient(
        "http://toolserver",
        transport=httpx.ASGITransport(app=app),
        max_retries=0,
    )
    task_id = new_task_id()
    binding = SandboxBinding.from_client(client, task_id, workspace_dir=tmp_path)
    ctx = ToolContext(
        task_id=task_id,
        step_id=new_step_id(),
        sandbox=binding,
        workspace_dir=tmp_path,
    )
    try:
        docx_res = await TOOL.run(FileReadArgs(path="spec.docx"), ctx)
        assert docx_res.ok is True
        assert isinstance(docx_res.output, dict)
        assert docx_res.output["kind"] == "document"
        assert "Architecture Decision Record" in str(docx_res.output["content"])

        xlsx_res = await TOOL.run(FileReadArgs(path="data.xlsx"), ctx)
        assert xlsx_res.ok is True
        assert isinstance(xlsx_res.output, dict)
        assert "latency_ms" in str(xlsx_res.output["content"])

        pdf_res = await TOOL.run(FileReadArgs(path="blank.pdf"), ctx)
        assert pdf_res.ok is True
        assert isinstance(pdf_res.output, dict)
        assert pdf_res.output["format"] == "pdf"
        assert pdf_res.output["pages_or_sheets"] == 1

        img_res = await TOOL.run(FileReadArgs(path="pixel.png"), ctx)
        assert img_res.ok is True
        assert isinstance(img_res.output, dict)
        assert img_res.output["kind"] == "image"
        block = img_res.output["image_block"]
        assert isinstance(block, dict)
        assert block["type"] == "image"
        assert block["media_type"] == "image/png"
        assert base64.b64decode(block["data_or_ref"]) == _PNG_1X1
    finally:
        await client.aclose()
