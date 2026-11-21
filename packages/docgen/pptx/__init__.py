"""PPTX deck generation, layout, chart, theme, validation, and preview package.

Callers: packages/docgen/__init__.py, packages/tools/pptx_create.
Constraints: Pure-Python OOXML ZIP writer (no external python-pptx required).
"""

from __future__ import annotations

from packages.docgen.pptx.builder import DeckBuilder, DeckSpec, SlideSpec
from packages.docgen.pptx.charts import ChartDataSpec, build_chart_xml
from packages.docgen.pptx.layouts import LAYOUT_NAMES, SlideLayoutKind, render_slide_xml
from packages.docgen.pptx.notes import SpeakerNote, build_notes_xml
from packages.docgen.pptx.preview import PreviewResult, render_pptx_previews
from packages.docgen.pptx.themes import (
    PptxThemeStyle,
    apply_theme_to_slide,
    build_theme_xml,
)
from packages.docgen.pptx.validator import DeckValidationResult, validate_deck

__all__ = [
    "LAYOUT_NAMES",
    "ChartDataSpec",
    "DeckBuilder",
    "DeckSpec",
    "DeckValidationResult",
    "PptxThemeStyle",
    "PreviewResult",
    "SlideLayoutKind",
    "SlideSpec",
    "SpeakerNote",
    "apply_theme_to_slide",
    "build_chart_xml",
    "build_notes_xml",
    "build_theme_xml",
    "render_pptx_previews",
    "render_slide_xml",
    "validate_deck",
]
