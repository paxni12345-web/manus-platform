"""Built-in PDF document templates: report, letter, quote, and resume.

Callers: docgen/pdf/builder.py, packages/tools/pdf_create.
Constraints: Produces structured PdfSpec dictionaries for each template kind.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

PDF_TEMPLATES: Final[tuple[str, ...]] = ("report", "letter", "quote", "resume")


def render_pdf_template(
    template_name: str,
    data: Mapping[str, Any],
    *,
    theme: str = "clean-light",
) -> dict[str, Any]:
    """Expand a named PDF template into a structured PdfSpec dict."""
    kind = template_name.strip().lower()
    if kind not in PDF_TEMPLATES:
        available = ", ".join(PDF_TEMPLATES)
        raise ValueError(
            f"Unknown PDF template {template_name!r}. Available: {available}"
        )

    blocks: list[dict[str, Any]] = []
    title = str(data.get("title", kind.title()))

    if kind == "report":
        if data.get("cover"):
            blocks.append(
                {
                    "type": "cover",
                    "title": title,
                    "subtitle": str(data.get("subtitle", "")),
                }
            )
        for sec in data.get("sections", []):
            if isinstance(sec, Mapping):
                blocks.append(
                    {"type": "heading", "level": 1, "text": str(sec.get("heading", ""))}
                )
                blocks.append({"type": "paragraph", "text": str(sec.get("body", ""))})
    elif kind == "letter":
        blocks.append({"type": "paragraph", "text": f"Date: {data.get('date', '')}"})
        blocks.append({"type": "paragraph", "text": f"To: {data.get('recipient', '')}"})
        blocks.append(
            {"type": "heading", "level": 1, "text": str(data.get("subject", title))}
        )
        blocks.append({"type": "paragraph", "text": str(data.get("body", ""))})
        blocks.append(
            {"type": "paragraph", "text": f"Sincerely, {data.get('sender', '')}"}
        )
    elif kind == "quote":
        qnum = data.get("quote_number", "Q-001")
        blocks.append({"type": "heading", "level": 1, "text": f"Quotation: {qnum}"})
        blocks.append(
            {"type": "paragraph", "text": f"Client: {data.get('client', '')}"}
        )
        items = data.get("items", [])
        rows = [
            [str(it.get("name", "")), str(it.get("qty", 1)), str(it.get("price", 0))]
            for it in items
            if isinstance(it, Mapping)
        ]
        blocks.append(
            {"type": "table", "headers": ["Item", "Qty", "Price"], "rows": rows}
        )
        blocks.append({"type": "paragraph", "text": f"Total: {data.get('total', '')}"})
    elif kind == "resume":
        blocks.append(
            {"type": "heading", "level": 1, "text": str(data.get("name", title))}
        )
        blocks.append({"type": "paragraph", "text": str(data.get("contact", ""))})
        blocks.append({"type": "paragraph", "text": str(data.get("summary", ""))})
        for exp in data.get("experience", []):
            if isinstance(exp, Mapping):
                blocks.append(
                    {"type": "heading", "level": 2, "text": str(exp.get("role", ""))}
                )
                blocks.append(
                    {"type": "paragraph", "text": str(exp.get("details", ""))}
                )

    return {"title": title, "theme": theme, "blocks": blocks}
