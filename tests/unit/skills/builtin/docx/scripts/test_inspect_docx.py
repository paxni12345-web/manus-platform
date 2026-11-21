"""Unit tests for packages/skills/builtin/docx/scripts/inspect_docx.py."""

from __future__ import annotations

import zipfile
from pathlib import Path

from packages.skills.builtin.docx.scripts.inspect_docx import inspect_docx


def test_inspect_docx_extracts_headings_tables_and_words(tmp_path: Path) -> None:
    docx_path = tmp_path / "sample.docx"
    doc_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:pPr><w:pStyle w:val="Heading1"/></w:pPr>
      <w:r><w:t>Executive Summary</w:t></w:r>
    </w:p>
    <w:p><w:r><w:t>Quarterly revenue grew strongly.</w:t></w:r></w:p>
    <w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
  </w:body>
</w:document>"""
    with zipfile.ZipFile(docx_path, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/media/chart.png", b"png-bytes")

    report = inspect_docx(docx_path)
    assert report["heading_count"] == 1
    assert report["table_count"] == 1
    assert report["image_count"] == 1
    assert report["word_count"] >= 6
