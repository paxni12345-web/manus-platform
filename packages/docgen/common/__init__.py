"""Docgen common utilities: themes, fonts, layout, units, images, and validators.

Callers: docgen builders (pptx, docx, xlsx, pdf, charts, html_report).
Constraints: Pure Python + stdlib; optional Pillow/pythainlp acceleration.
"""

from __future__ import annotations

from packages.docgen.common.fonts import FontInfo, FontResolution, resolve_font
from packages.docgen.common.images import (
    ImageInfo,
    PreparedImage,
    compute_scaled_size,
    inspect_image_bytes,
    prepare_image,
)
from packages.docgen.common.layout import (
    Box,
    is_thai_char,
    segment_thai_words,
    wrap_text,
)
from packages.docgen.common.theme import (
    THEMES,
    Theme,
    ThemeColors,
    ThemeFonts,
    ThemeSpacing,
    contrast_ratio,
    get_theme,
    meets_wcag_aa,
)
from packages.docgen.common.units import (
    cm_to_emu,
    cm_to_pt,
    emu_to_cm,
    emu_to_pt,
    inch_to_emu,
    parse_length_pt,
    pt_to_cm,
    pt_to_emu,
    pt_to_px,
    px_to_pt,
)
from packages.docgen.common.validators import (
    ValidationIssue,
    ValidationSeverity,
    check_image_ref,
    check_min_font_size,
    check_text_overflow,
)

__all__ = [
    "THEMES",
    "Box",
    "FontInfo",
    "FontResolution",
    "ImageInfo",
    "PreparedImage",
    "Theme",
    "ThemeColors",
    "ThemeFonts",
    "ThemeSpacing",
    "ValidationIssue",
    "ValidationSeverity",
    "check_image_ref",
    "check_min_font_size",
    "check_text_overflow",
    "cm_to_emu",
    "cm_to_pt",
    "compute_scaled_size",
    "contrast_ratio",
    "emu_to_cm",
    "emu_to_pt",
    "get_theme",
    "inch_to_emu",
    "inspect_image_bytes",
    "is_thai_char",
    "meets_wcag_aa",
    "parse_length_pt",
    "prepare_image",
    "pt_to_cm",
    "pt_to_emu",
    "pt_to_px",
    "px_to_pt",
    "resolve_font",
    "segment_thai_words",
    "wrap_text",
]
