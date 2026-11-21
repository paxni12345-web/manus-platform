"""Semantic DOCX styles (Title, Heading 1-3, Normal, Quote, Code) bound to Theme.

Callers: docgen/docx/builder.py.
Constraints: Uses python-docx RGBColor/Pt; handles missing styles gracefully.
"""

from __future__ import annotations

from typing import Any

from docx.document import Document as DocxDocument
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt, RGBColor

from packages.docgen.common.theme import Theme, get_theme


def _rgb(hex_color: str) -> RGBColor:
    cleaned = hex_color.strip().lstrip("#")
    return RGBColor(
        int(cleaned[0:2], 16),
        int(cleaned[2:4], 16),
        int(cleaned[4:6], 16),
    )


def _get_or_create_style(doc: DocxDocument, name: str) -> Any:
    styles = doc.styles
    if name in styles:
        return styles[name]
    return styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)


def apply_theme_styles(doc: DocxDocument, theme: Theme | str | None = None) -> Theme:
    """Configure Title, Heading 1-3, Normal, Quote, and Code styles from Theme."""
    resolved = theme if isinstance(theme, Theme) else get_theme(theme)
    body_pt = resolved.spacing.body_size_pt
    scale = resolved.spacing.heading_scale

    normal = _get_or_create_style(doc, "Normal")
    normal.font.name = resolved.fonts.body
    normal.font.size = Pt(body_pt)
    normal.font.color.rgb = _rgb(resolved.colors.text)

    title = _get_or_create_style(doc, "Title")
    title.font.name = resolved.fonts.heading
    title.font.size = Pt(round(body_pt * (scale**3), 1))
    title.font.bold = True
    title.font.color.rgb = _rgb(resolved.colors.primary)

    for level in (1, 2, 3):
        h_style = _get_or_create_style(doc, f"Heading {level}")
        h_style.font.name = resolved.fonts.heading
        exponent = 3 - level
        h_style.font.size = Pt(round(body_pt * (scale ** max(1, exponent)), 1))
        h_style.font.bold = True
        h_style.font.color.rgb = _rgb(
            resolved.colors.primary if level == 1 else resolved.colors.secondary
        )

    quote = _get_or_create_style(doc, "Quote")
    quote.font.name = resolved.fonts.body
    quote.font.size = Pt(body_pt)
    quote.font.italic = True
    quote.font.color.rgb = _rgb(resolved.colors.muted)

    code = _get_or_create_style(doc, "Code")
    code.font.name = resolved.fonts.mono
    code.font.size = Pt(max(9.0, body_pt - 1.5))
    code.font.color.rgb = _rgb(resolved.colors.text)

    return resolved
