"""DOCX generation, styles, TOC, tables, headers/footers, citations, and validation.

Callers: packages/docgen/__init__.py, packages/tools/docx_create.
Constraints: Uses python-docx; applies WCAG-AA Theme tokens.
"""

from __future__ import annotations

from packages.docgen.docx.builder import DocBlock, DocBuilder, DocSpec
from packages.docgen.docx.citations import (
    Citation,
    append_bibliography,
    format_citation_entry,
)
from packages.docgen.docx.headers_footers import apply_headers_footers
from packages.docgen.docx.styles import apply_theme_styles
from packages.docgen.docx.tables import add_styled_table
from packages.docgen.docx.toc import TocEntry, add_table_of_contents, number_headings
from packages.docgen.docx.validator import DocValidationResult, validate_docx_spec

__all__ = [
    "Citation",
    "DocBlock",
    "DocBuilder",
    "DocSpec",
    "DocValidationResult",
    "TocEntry",
    "add_styled_table",
    "add_table_of_contents",
    "append_bibliography",
    "apply_headers_footers",
    "apply_theme_styles",
    "format_citation_entry",
    "number_headings",
    "validate_docx_spec",
]
