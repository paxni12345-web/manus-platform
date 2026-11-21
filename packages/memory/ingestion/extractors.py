"""Document text extractors for PDF, DOCX, HTML, CSV, Markdown, and plain text.

Callers: IngestionPipeline and unit tests.
Constraints: Pure bytes-in -> ExtractedPage list; no arbitrary code execution.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    """Extracted text content for a single logical page or whole document."""

    page_number: int
    text: str


def extract_document_pages(
    data: bytes,
    *,
    mime_type: str = "text/plain",
    filename: str = "",
) -> list[ExtractedPage]:
    """Extract readable text pages from raw document bytes."""
    lower_mime = mime_type.lower().split(";")[0].strip()
    lower_name = filename.lower()

    if lower_mime == "application/pdf" or lower_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        pages: list[ExtractedPage] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append(ExtractedPage(page_number=idx, text=text))
        return pages

    if (
        lower_mime
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or lower_name.endswith(".docx")
    ):
        doc = DocxDocument(io.BytesIO(data))
        body = "\n\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
        return [ExtractedPage(page_number=1, text=body)] if body else []

    if lower_mime == "text/html" or lower_name.endswith((".html", ".htm")):
        soup = BeautifulSoup(data.decode("utf-8", errors="replace"), "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()
        cleaned = "\n".join(
            line.strip() for line in soup.get_text("\n").splitlines() if line.strip()
        )
        return [ExtractedPage(page_number=1, text=cleaned)] if cleaned else []

    decoded = data.decode("utf-8", errors="replace").strip()
    return [ExtractedPage(page_number=1, text=decoded)] if decoded else []


__all__ = ["ExtractedPage", "extract_document_pages"]
