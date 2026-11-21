"""Unit tests for packages/docgen/docx/headers_footers.py."""

from __future__ import annotations

from docx import Document

from packages.docgen.docx.headers_footers import apply_headers_footers


def test_headers_footers_and_page_number_fields() -> None:
    doc = Document()
    apply_headers_footers(
        doc, header_text="Confidential", footer_text="Acme Corp", page_numbers=True
    )
    sec = doc.sections[0]
    assert sec.header.paragraphs[0].text == "Confidential"
    footer_xml = sec.footer.paragraphs[0]._p.xml
    assert "PAGE" in footer_xml
    assert "NUMPAGES" in footer_xml
