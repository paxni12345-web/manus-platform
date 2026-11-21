"""PDF validator: embedded fonts, Thai glyph integrity, and file size checks.

Callers: docgen/pdf/__init__.py, packages/tools/pdf_create.
Constraints: Uses pypdf.PdfReader to inspect page fonts and extracted text.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from pypdf import PdfReader

from packages.docgen.common.validators import ValidationIssue, ValidationSeverity
from packages.docgen.pdf.thai_shaping import shape_thai_text

DEFAULT_MAX_PDF_BYTES: Final[int] = 50 * 1024 * 1024


@dataclass(slots=True)
class PdfValidationResult:
    """Validation outcome for a generated PDF file."""

    ok: bool
    page_count: int = 0
    file_size_bytes: int = 0
    fonts: list[str] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)


def validate_pdf_file(
    pdf_path: Path,
    *,
    require_fonts: bool = True,
    max_bytes: int = DEFAULT_MAX_PDF_BYTES,
) -> PdfValidationResult:
    """Inspect pdf_path for fonts, Thai glyph integrity, and size bounds."""
    if not pdf_path.is_file():
        return PdfValidationResult(
            ok=False,
            issues=[
                ValidationIssue(
                    code="PDF_NOT_FOUND",
                    message=f"PDF file not found: {pdf_path}",
                    location="file",
                    severity=ValidationSeverity.error,
                )
            ],
        )

    size_bytes = pdf_path.stat().st_size
    issues: list[ValidationIssue] = []
    if size_bytes > max_bytes:
        issues.append(
            ValidationIssue(
                code="PDF_TOO_LARGE",
                message=f"PDF size {size_bytes} exceeds max {max_bytes} bytes.",
                location="file",
                severity=ValidationSeverity.warning,
            )
        )

    reader = PdfReader(str(pdf_path))
    fonts_found: set[str] = set()
    for p_idx, page in enumerate(reader.pages, start=1):
        resources = page.get("/Resources")
        if resources is not None:
            font_dict = resources.get("/Font")
            if font_dict is not None:
                for font_ref in font_dict.values():
                    font_obj = font_ref.get_object()
                    base_font = font_obj.get("/BaseFont")
                    if base_font is not None:
                        fonts_found.add(str(base_font).lstrip("/"))

        text = page.extract_text() or ""
        if text:
            shaped = shape_thai_text(text)
            if shaped.missing_glyphs or shaped.had_floating_marks:
                issues.append(
                    ValidationIssue(
                        code="THAI_GLYPH_ISSUE",
                        message="Detected missing or floating Thai glyphs on page.",
                        location=f"page:{p_idx}",
                        severity=ValidationSeverity.warning,
                    )
                )

    if require_fonts and not fonts_found:
        issues.append(
            ValidationIssue(
                code="MISSING_FONT",
                message="No embedded or declared fonts found in PDF.",
                location="document",
                severity=ValidationSeverity.error,
            )
        )

    has_errors = any(i.severity == ValidationSeverity.error for i in issues)
    return PdfValidationResult(
        ok=not has_errors,
        page_count=len(reader.pages),
        file_size_bytes=size_bytes,
        fonts=sorted(fonts_found),
        issues=issues,
    )
