"""In-browser PDF detection, text extraction, and source download resolution.

Callers: browser_ext2 pdf_viewer pattern.
Constraints: ADR-003 compliant; no Playwright dependency.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from pypdf import PdfReader


@dataclass(frozen=True, slots=True)
class PdfViewerInfo:
    """Detected PDF embed or viewer metadata."""

    detected: bool
    source_url: str
    viewer_kind: str
    inline_text: str


def inspect_pdf_viewer(html: str, *, base_url: str = "") -> PdfViewerInfo:
    """Detect embedded PDF objects, iframes, or PDF.js text layers in HTML."""
    soup = BeautifulSoup(html, "html.parser")

    for tag_name, attr in (("embed", "src"), ("object", "data"), ("iframe", "src")):
        for el in soup.find_all(tag_name):
            src = str(el.get(attr, "")).strip()
            mime = str(el.get("type", "")).lower()
            if mime == "application/pdf" or ".pdf" in src.lower():
                resolved = urljoin(base_url, src) if base_url and src else src
                return PdfViewerInfo(
                    detected=True,
                    source_url=resolved,
                    viewer_kind=tag_name,
                    inline_text="",
                )

    text_layer = soup.find(class_=lambda c: bool(c and "textLayer" in str(c)))
    if text_layer is not None:
        txt = " ".join(text_layer.get_text(" ", strip=True).split())
        dl = soup.find("a", attrs={"download": True})
        src = str(dl["href"]) if dl and dl.get("href") else ""
        resolved = urljoin(base_url, src) if base_url and src else src
        return PdfViewerInfo(
            detected=True,
            source_url=resolved,
            viewer_kind="pdfjs_text_layer",
            inline_text=txt,
        )

    return PdfViewerInfo(
        detected=False,
        source_url="",
        viewer_kind="",
        inline_text="",
    )


def extract_pdf_bytes_text(pdf_bytes: bytes) -> str:
    """Extract text from raw PDF bytes using pypdf."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(p.strip() for p in pages if p.strip())
