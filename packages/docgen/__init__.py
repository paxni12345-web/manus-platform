"""Docgen package exports: builders, converters, charts, HTML reports, thumbnails.

Callers: packages/tools/{docx,pptx,xlsx,pdf,chart}_create, file_convert.
Constraints: Depends only on contracts, config, security, and installed doc libraries.
"""

from __future__ import annotations

from packages.docgen.charts.chart_spec import ChartSpec, validate_chart_spec
from packages.docgen.charts.render_matplotlib import render_chart_matplotlib
from packages.docgen.charts.render_plotly import render_chart_plotly
from packages.docgen.common.theme import THEMES, Theme, get_theme
from packages.docgen.convert import ConvertResult, convert_document
from packages.docgen.docx.builder import DocBuilder, DocSpec
from packages.docgen.html_report.builder import HtmlReportBuilder, HtmlReportSpec
from packages.docgen.pdf.builder import PdfBuilder, PdfSpec
from packages.docgen.pptx.builder import DeckBuilder, DeckSpec
from packages.docgen.thumbnails import ThumbnailResult, generate_thumbnail
from packages.docgen.xlsx.builder import WorkbookBuilder, WorkbookSpec

__all__ = [
    "THEMES",
    "ChartSpec",
    "ConvertResult",
    "DeckBuilder",
    "DeckSpec",
    "DocBuilder",
    "DocSpec",
    "HtmlReportBuilder",
    "HtmlReportSpec",
    "PdfBuilder",
    "PdfSpec",
    "Theme",
    "ThumbnailResult",
    "WorkbookBuilder",
    "WorkbookSpec",
    "convert_document",
    "generate_thumbnail",
    "get_theme",
    "render_chart_matplotlib",
    "render_chart_plotly",
    "validate_chart_spec",
]
