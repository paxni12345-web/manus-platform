"""PDF generation, Thai shaping, templates, HTML->PDF, merge/split, and validation.

Callers: packages/docgen/__init__.py, packages/tools/pdf_create.
Constraints: Uses pypdf for merge/split/inspect; pure-Python/reportlab PdfBuilder.
"""

from __future__ import annotations

from packages.docgen.pdf.builder import PdfBuilder, PdfSpec
from packages.docgen.pdf.from_html import HtmlPdfResult, html_to_pdf
from packages.docgen.pdf.merge_split import merge_pdfs, rotate_pdf, split_pdf
from packages.docgen.pdf.templates import PDF_TEMPLATES, render_pdf_template
from packages.docgen.pdf.thai_shaping import (
    ThaiShapingResult,
    shape_thai_text,
    wrap_thai_pdf_lines,
)
from packages.docgen.pdf.validator import PdfValidationResult, validate_pdf_file

__all__ = [
    "PDF_TEMPLATES",
    "HtmlPdfResult",
    "PdfBuilder",
    "PdfSpec",
    "PdfValidationResult",
    "ThaiShapingResult",
    "html_to_pdf",
    "merge_pdfs",
    "render_pdf_template",
    "rotate_pdf",
    "shape_thai_text",
    "split_pdf",
    "validate_pdf_file",
    "wrap_thai_pdf_lines",
]
