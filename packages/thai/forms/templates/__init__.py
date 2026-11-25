"""Shared template render dataclass and deterministic DOCX/PDF helpers.

Callers: packages/thai/forms/engine.py and 30 forms/templates/*/render.py modules.
Constraints: Uses python-docx (installed) and pure-Python PDF generation; no reportlab.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any, Literal

import docx

from packages.thai.forms.disclaimer import DISCLAIMER_TH, ensure_disclaimer


@dataclass(frozen=True, slots=True)
class RenderedDocument:
    """Output artifact produced by rendering a Thai formal document template."""

    template_id: str
    fmt: Literal["docx", "pdf"]
    content_bytes: bytes
    text_preview: str
    disclaimer_included: bool
    metadata: dict[str, Any] = field(default_factory=dict)


def _pdf_escape(text: str) -> str:
    ascii_safe = "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in text)
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_minimal_pdf(
    title: str,
    lines: Sequence[str],
    *,
    font_name: str = "THSarabunNew",
) -> bytes:
    """Build a valid deterministic PDF 1.4 document referencing a Thai font."""
    body_text = ensure_disclaimer("\n".join([title, *lines]))
    safe_lines = body_text.splitlines()
    stream_ops = ["BT", f"/{font_name} 12 Tf", "50 760 Td"]
    for idx, line in enumerate(safe_lines[:45]):
        if idx > 0:
            stream_ops.append("0 -15 Td")
        stream_ops.append(f"({_pdf_escape(line)}) Tj")
    stream_ops.append("ET")
    stream_bytes = "\n".join(stream_ops).encode("latin-1", errors="replace")

    objs: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 595 842] "
            b"/Resources << /Font << /"
            + font_name.encode("ascii")
            + b" 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        (
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /"
            + font_name.encode("ascii")
            + b" >>\nendobj\n"
        ),
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    buf = BytesIO()
    buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        (
            f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return buf.getvalue()


def build_thai_docx(
    title: str,
    sections: Sequence[tuple[str, str]],
    *,
    font_name: str = "TH Sarabun New",
) -> bytes:
    """Build a valid DOCX byte payload using python-docx with Thai font & disclaimer."""
    document = docx.Document()
    normal_style: Any = document.styles["Normal"]
    if normal_style is not None and getattr(normal_style, "font", None) is not None:
        normal_style.font.name = font_name

    heading = document.add_paragraph(title)
    for run in heading.runs:
        run.font.name = font_name
        run.bold = True

    combined_text_parts: list[str] = [title]
    for label, value in sections:
        line = f"{label}: {value}" if label else value
        combined_text_parts.append(line)
        para = document.add_paragraph(line)
        for run in para.runs:
            run.font.name = font_name

    full_text = "\n".join(combined_text_parts)
    if DISCLAIMER_TH not in full_text:
        disc_para = document.add_paragraph(DISCLAIMER_TH)
        for run in disc_para.runs:
            run.font.name = font_name

    out = BytesIO()
    document.save(out)
    return out.getvalue()


__all__ = [
    "RenderedDocument",
    "build_minimal_pdf",
    "build_thai_docx",
]
