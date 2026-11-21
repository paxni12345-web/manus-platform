"""Unit tests for document extractors (HTML, plain text, markdown)."""

from __future__ import annotations

from packages.memory.ingestion.extractors import extract_document_pages


def test_extract_document_pages_strips_html_scripts_and_decodes_text() -> None:
    html = (
        b"<html><head><script>alert(1)</script></head>"
        b"<body><h1>Hi</h1><p>World</p></body></html>"
    )
    pages = extract_document_pages(html, mime_type="text/html", filename="page.html")
    assert len(pages) == 1
    assert "alert(1)" not in pages[0].text
    assert "Hi" in pages[0].text

    txt_pages = extract_document_pages(
        b"Thai text: "
        b"\xe0\xb8\xaa\xe0\xb8\xa7\xe0\xb8\xb1\xe0\xb8\xaa\xe0\xb8\x94\xe0\xb8\xb5"
    )
    assert len(txt_pages) == 1
    assert "สวัสดี" in txt_pages[0].text
