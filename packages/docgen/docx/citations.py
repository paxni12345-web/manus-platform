"""Bibliography and footnote citation helpers for DOCX documents.

Callers: docgen/docx/builder.py.
Constraints: Formats numbered citations and appends a References section.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from docx.document import Document as DocxDocument


@dataclass(frozen=True, slots=True)
class Citation:
    """Bibliographic source record."""

    id: str
    title: str
    author: str = ""
    year: str = ""
    url: str = ""


def format_citation_entry(index: int, citation: Citation) -> str:
    """Format a single citation into a readable reference line."""
    parts: list[str] = [f"[{index}]"]
    if citation.author:
        parts.append(f"{citation.author.rstrip('.')}.")
    if citation.year:
        parts.append(f"({citation.year}).")
    parts.append(citation.title)
    if citation.url:
        parts.append(f"— {citation.url}")
    return " ".join(parts)


def append_bibliography(
    doc: DocxDocument,
    citations: Sequence[Citation],
    *,
    heading: str = "References",
) -> list[str]:
    """Append a References section to doc and return formatted entries."""
    if not citations:
        return []
    doc.add_heading(heading, level=1)
    rendered: list[str] = []
    for idx, citation in enumerate(citations, start=1):
        line = format_citation_entry(idx, citation)
        doc.add_paragraph(line)
        rendered.append(line)
    return rendered
