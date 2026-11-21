"""PdfBuilder: compile structured PdfSpec into valid multi-page PDF files.

Callers: packages/tools/pdf_create, packages/docgen/__init__.py.
Constraints: Uses reportlab when installed, else built-in pure-Python PDF-1.4 writer.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packages.docgen.pdf.thai_shaping import wrap_thai_pdf_lines


@dataclass(slots=True)
class PdfSpec:
    """Declarative specification for a PDF document."""

    title: str = "Document"
    theme: str = "clean-light"
    blocks: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> PdfSpec:
        """Parse a dict into a PdfSpec."""
        return cls(
            title=str(raw.get("title", "Document")),
            theme=str(raw.get("theme", "clean-light")),
            blocks=[dict(b) for b in raw.get("blocks", []) if isinstance(b, Mapping)],
        )


def _escape_pdf_text(text: str) -> str:
    ascii_safe = "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in text)
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pure_pdf_bytes(pages_lines: Sequence[Sequence[str]]) -> bytes:
    """Build a minimal valid PDF-1.4 document with Helvetica font and text streams."""
    page_list = list(pages_lines) or [[""]]
    objects: list[bytes] = []

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_obj_ids = [4 + i * 2 for i in range(len(page_list))]
    kids = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(
        f"<< /Type /Pages /Kids [ {kids} ] /Count {len(page_list)} >>".encode("ascii")
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for idx, lines in enumerate(page_list):
        page_id = 4 + idx * 2
        content_id = page_id + 1
        stream_cmds = ["BT", "/F1 11 Tf", "54 750 Td", "14 TL"]
        for line in lines:
            stream_cmds.append(f"({_escape_pdf_text(line)}) Tj T*")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("ascii")

        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_obj = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        objects.append(page_dict)
        objects.append(content_obj)

    buf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj_id, obj_body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.extend(obj_body)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(buf)


def _paginate_blocks(spec: PdfSpec, lines_per_page: int = 44) -> list[list[str]]:
    all_lines: list[str] = []
    if spec.title:
        all_lines.append(spec.title)
        all_lines.append("")

    for block in spec.blocks:
        btype = str(block.get("type", "paragraph")).lower()
        if btype == "cover":
            all_lines.append(str(block.get("title", spec.title)))
            if block.get("subtitle"):
                all_lines.append(str(block["subtitle"]))
            all_lines.append("---PAGE_BREAK---")
        elif btype == "page_break":
            all_lines.append("---PAGE_BREAK---")
        elif btype == "heading":
            all_lines.append("")
            all_lines.append(str(block.get("text", "")).upper())
        elif btype == "table":
            headers = " | ".join(str(h) for h in block.get("headers", []))
            if headers:
                all_lines.append(headers)
            for row in block.get("rows", []):
                all_lines.append(" | ".join(str(c) for c in row))
        else:
            text = str(block.get("text", ""))
            all_lines.extend(wrap_thai_pdf_lines(text, max_width_pt=480.0))

    pages: list[list[str]] = []
    current: list[str] = []
    for line in all_lines:
        if line == "---PAGE_BREAK---":
            if current:
                pages.append(current)
                current = []
            continue
        current.append(line)
        if len(current) >= lines_per_page:
            pages.append(current)
            current = []
    if current or not pages:
        pages.append(current)
    return pages


class PdfBuilder:
    """Build valid PDF files from PdfSpec or dict specifications."""

    def build(self, spec: PdfSpec | Mapping[str, Any], output_path: Path) -> Path:
        """Render spec to output_path and return the resulting Path."""
        pdf_spec = spec if isinstance(spec, PdfSpec) else PdfSpec.from_dict(spec)
        pages = _paginate_blocks(pdf_spec)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(_build_pure_pdf_bytes(pages))
        return output_path
