"""Unit tests for `packages.sandbox.toolserver.services.doc_extract`.

Callers: Pytest B09 unit test suite.
Constraints: Tests CSV, DOCX, XLSX, PPTX, PDF extraction and corrupt-file errors.
"""

from __future__ import annotations

import importlib
import zipfile
from pathlib import Path

import docx
import pytest
from pypdf.errors import PyPdfError

from packages.sandbox.toolserver.services.doc_extract import extract_document


def _write_minimal_pptx(path: Path, slide_texts: list[str]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for idx, text in enumerate(slide_texts, 1):
            xml = (
                "<p:sld xmlns:p='http://schemas.openxmlformats.org/presentationml/2006/main'"
                " xmlns:a='http://schemas.openxmlformats.org/drawingml/2006/main'>"
                f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{text}</a:t>"
                "</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
            )
            zf.writestr(f"ppt/slides/slide{idx}.xml", xml)


def _write_minimal_pdf(path: Path, text: str) -> None:
    pypdf = importlib.import_module("pypdf")
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with path.open("wb") as handle:
        writer.write(handle)
    _ = text


def test_doc_extract_csv_docx_xlsx_pptx_pdf(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    csv_path.write_text("name,score\nalice,95\n", encoding="utf-8")
    csv_doc = extract_document(csv_path, workspace_root=tmp_path)
    assert csv_doc.format == "csv"
    assert "alice | 95" in csv_doc.text

    docx_path = tmp_path / "report.docx"
    d = docx.Document()
    d.add_paragraph("Executive Summary")
    d.save(str(docx_path))
    docx_doc = extract_document(docx_path, workspace_root=tmp_path)
    assert docx_doc.format == "docx"
    assert "Executive Summary" in docx_doc.text

    openpyxl = importlib.import_module("openpyxl")
    xlsx_path = tmp_path / "sheet.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Metrics"
    ws.append(["kpi", "value"])
    ws.append(["latency_ms", 42])
    wb.save(str(xlsx_path))
    wb.close()
    xlsx_doc = extract_document(xlsx_path, workspace_root=tmp_path)
    assert xlsx_doc.format == "xlsx"
    assert xlsx_doc.pages_or_sheets == 1
    assert "latency_ms | 42" in xlsx_doc.text

    pptx_path = tmp_path / "deck.pptx"
    _write_minimal_pptx(pptx_path, ["Slide One Title", "Slide Two Summary"])
    pptx_doc = extract_document(pptx_path, workspace_root=tmp_path)
    assert pptx_doc.format == "pptx"
    assert pptx_doc.pages_or_sheets == 2
    assert "Slide Two Summary" in pptx_doc.text

    pdf_path = tmp_path / "sample.pdf"
    _write_minimal_pdf(pdf_path, "PDF Page")
    pdf_doc = extract_document(pdf_path, workspace_root=tmp_path)
    assert pdf_doc.format == "pdf"
    assert pdf_doc.pages_or_sheets == 1


def test_doc_extract_errors_on_corrupt_or_missing_or_escaped(tmp_path: Path) -> None:
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"not-a-valid-pdf")
    with pytest.raises((PyPdfError, ValueError)):
        extract_document(bad_pdf, workspace_root=tmp_path)

    bad_pptx = tmp_path / "corrupt.pptx"
    bad_pptx.write_bytes(b"not-a-zip")
    with pytest.raises(zipfile.BadZipFile):
        extract_document(bad_pptx, workspace_root=tmp_path)

    with pytest.raises(FileNotFoundError):
        extract_document(tmp_path / "missing.csv", workspace_root=tmp_path)

    outside = tmp_path.parent / "escaped.txt"
    outside.write_text("hi", encoding="utf-8")
    try:
        with pytest.raises(PermissionError):
            extract_document(outside, workspace_root=tmp_path)
    finally:
        outside.unlink(missing_ok=True)
