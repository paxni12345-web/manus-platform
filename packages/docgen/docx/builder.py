"""DocBuilder: compile structured blocks/specs into valid .docx documents.

Callers: packages/tools/docx_create, packages/docgen/__init__.py.
Constraints: Supports heading, paragraph, list, table, image, footnote, quote, code,
page_break, toc, and citations.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from docx import Document
from docx.shared import Inches

from packages.docgen.docx.citations import Citation, append_bibliography
from packages.docgen.docx.headers_footers import apply_headers_footers
from packages.docgen.docx.styles import apply_theme_styles
from packages.docgen.docx.tables import add_styled_table
from packages.docgen.docx.toc import add_table_of_contents, number_headings


@dataclass(slots=True)
class DocBlock:
    """Single content block in a DOCX specification."""

    type: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class DocSpec:
    """Declarative specification for a DOCX document."""

    title: str = ""
    theme: str = "clean-light"
    toc: bool = False
    header: str = ""
    footer: str = ""
    page_numbers: bool = True
    blocks: list[dict[str, Any]] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> DocSpec:
        """Parse a mapping into a DocSpec."""
        cits = [
            Citation(
                id=str(c.get("id", idx)),
                title=str(c.get("title", "")),
                author=str(c.get("author", "")),
                year=str(c.get("year", "")),
                url=str(c.get("url", "")),
            )
            for idx, c in enumerate(raw.get("citations", []), start=1)
            if isinstance(c, Mapping)
        ]
        return cls(
            title=str(raw.get("title", "")),
            theme=str(raw.get("theme", "clean-light")),
            toc=bool(raw.get("toc", False)),
            header=str(raw.get("header", "")),
            footer=str(raw.get("footer", "")),
            page_numbers=bool(raw.get("page_numbers", True)),
            blocks=[dict(b) for b in raw.get("blocks", []) if isinstance(b, Mapping)],
            citations=cits,
        )


class DocBuilder:
    """Build .docx files from DocSpec or dict specifications."""

    def build(self, spec: DocSpec | Mapping[str, Any], output_path: Path) -> Path:
        """Render spec to output_path and return the resulting Path."""
        doc_spec = spec if isinstance(spec, DocSpec) else DocSpec.from_dict(spec)
        doc = Document()
        apply_theme_styles(doc, doc_spec.theme)

        if doc_spec.title:
            doc.add_heading(doc_spec.title, level=0)

        headings = [
            (int(b.get("level", 1)), str(b.get("text", "")))
            for b in doc_spec.blocks
            if str(b.get("type", "")).lower() == "heading"
        ]
        toc_entries = number_headings(headings)
        if doc_spec.toc and toc_entries:
            add_table_of_contents(doc, toc_entries)

        heading_idx = 0
        for block in doc_spec.blocks:
            btype = str(block.get("type", "paragraph")).lower()
            if btype == "heading":
                level = max(1, min(6, int(block.get("level", 1))))
                text = str(block.get("text", ""))
                if heading_idx < len(toc_entries) and block.get("numbered"):
                    text = f"{toc_entries[heading_idx].number} {text}"
                heading_idx += 1
                doc.add_heading(text, level=level)
            elif btype == "paragraph":
                doc.add_paragraph(str(block.get("text", "")))
            elif btype == "quote":
                doc.add_paragraph(str(block.get("text", "")), style="Quote")
            elif btype == "code":
                doc.add_paragraph(str(block.get("text", "")), style="Code")
            elif btype == "list":
                ordered = bool(block.get("ordered", False))
                style_name = "List Number" if ordered else "List Bullet"
                for item in block.get("items", []):
                    doc.add_paragraph(str(item), style=style_name)
            elif btype == "table":
                add_styled_table(
                    doc,
                    headers=[str(h) for h in block.get("headers", [])],
                    rows=[[str(c) for c in row] for row in block.get("rows", [])],
                    col_widths_cm=block.get("col_widths_cm"),
                    repeat_header=bool(block.get("repeat_header", True)),
                )
            elif btype == "image":
                img_path = Path(str(block.get("path", "")))
                if img_path.is_file():
                    width_in = float(block.get("width_in", 5.0))
                    doc.add_picture(str(img_path), width=Inches(width_in))
                alt = str(block.get("alt", block.get("caption", ""))).strip()
                if alt:
                    doc.add_paragraph(alt, style="Quote")
            elif btype == "footnote":
                doc.add_paragraph(f"[Note] {block.get('text', '')}", style="Quote")
            elif btype == "page_break":
                doc.add_page_break()  # type: ignore[no-untyped-call]

        if doc_spec.citations:
            append_bibliography(doc, doc_spec.citations)

        if doc_spec.header or doc_spec.footer or doc_spec.page_numbers:
            apply_headers_footers(
                doc,
                header_text=doc_spec.header,
                footer_text=doc_spec.footer,
                page_numbers=doc_spec.page_numbers,
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(output_path))
        return output_path
