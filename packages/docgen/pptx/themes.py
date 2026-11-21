"""Apply docgen Theme to PPTX master theme XML and slide placeholders.

Callers: docgen/pptx/layouts.py, docgen/pptx/builder.py.
Constraints: Translates ThemeColors & ThemeFonts into DrawingML hex colors/fonts.
"""

from __future__ import annotations

from dataclasses import dataclass
from xml.sax.saxutils import escape

from packages.docgen.common.theme import Theme, get_theme


def _strip_hash(hex_color: str) -> str:
    return hex_color.strip().lstrip("#").upper()


@dataclass(frozen=True, slots=True)
class PptxThemeStyle:
    """Resolved PPTX color and font tokens derived from a docgen Theme."""

    name: str
    bg_hex: str
    surface_hex: str
    text_hex: str
    muted_hex: str
    primary_hex: str
    secondary_hex: str
    accent_hex: str
    heading_font: str
    body_font: str


def apply_theme_to_slide(theme: Theme | str | None = None) -> PptxThemeStyle:
    """Convert a Theme or theme name into PptxThemeStyle tokens."""
    resolved = get_theme(theme) if not isinstance(theme, Theme) else theme
    return PptxThemeStyle(
        name=resolved.name,
        bg_hex=_strip_hash(resolved.colors.background),
        surface_hex=_strip_hash(resolved.colors.surface),
        text_hex=_strip_hash(resolved.colors.text),
        muted_hex=_strip_hash(resolved.colors.muted),
        primary_hex=_strip_hash(resolved.colors.primary),
        secondary_hex=_strip_hash(resolved.colors.secondary),
        accent_hex=_strip_hash(resolved.colors.accent),
        heading_font=resolved.fonts.heading,
        body_font=resolved.fonts.body,
    )


def build_theme_xml(theme: Theme | str | None = None) -> str:
    """Generate OOXML ppt/theme/theme1.xml reflecting the given Theme."""
    style = apply_theme_to_slide(theme)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        f'name="{escape(style.name)}">'
        "<a:themeElements>"
        f'<a:clrScheme name="{escape(style.name)}">'
        f'<a:dk1><a:srgbClr val="{style.text_hex}"/></a:dk1>'
        f'<a:lt1><a:srgbClr val="{style.bg_hex}"/></a:lt1>'
        f'<a:dk2><a:srgbClr val="{style.muted_hex}"/></a:dk2>'
        f'<a:lt2><a:srgbClr val="{style.surface_hex}"/></a:lt2>'
        f'<a:accent1><a:srgbClr val="{style.primary_hex}"/></a:accent1>'
        f'<a:accent2><a:srgbClr val="{style.secondary_hex}"/></a:accent2>'
        f'<a:accent3><a:srgbClr val="{style.accent_hex}"/></a:accent3>'
        f'<a:accent4><a:srgbClr val="{style.primary_hex}"/></a:accent4>'
        f'<a:accent5><a:srgbClr val="{style.secondary_hex}"/></a:accent5>'
        f'<a:accent6><a:srgbClr val="{style.accent_hex}"/></a:accent6>'
        f'<a:hlink><a:srgbClr val="{style.primary_hex}"/></a:hlink>'
        f'<a:folHlink><a:srgbClr val="{style.muted_hex}"/></a:folHlink>'
        "</a:clrScheme>"
        '<a:fontScheme name="DocgenFonts">'
        "<a:majorFont>"
        f'<a:latin typeface="{escape(style.heading_font)}"/>'
        f'<a:ea typeface="{escape(style.heading_font)}"/>'
        f'<a:cs typeface="{escape(style.heading_font)}"/>'
        "</a:majorFont>"
        "<a:minorFont>"
        f'<a:latin typeface="{escape(style.body_font)}"/>'
        f'<a:ea typeface="{escape(style.body_font)}"/>'
        f'<a:cs typeface="{escape(style.body_font)}"/>'
        "</a:minorFont>"
        "</a:fontScheme>"
        '<a:fmtScheme name="DocgenFmt">'
        '<a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/>'
        "</a:solidFill></a:fillStyleLst>"
        '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/>'
        "</a:solidFill></a:ln></a:lnStyleLst>"
        "<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle>"
        "</a:effectStyleLst>"
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/>'
        "</a:solidFill></a:bgFillStyleLst>"
        "</a:fmtScheme>"
        "</a:themeElements></a:theme>"
    )
