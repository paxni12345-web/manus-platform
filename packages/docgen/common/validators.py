"""Shared document quality validators: text overflow, broken images, min font.

Callers: docgen/pptx/validator, docgen/docx/validator, docgen/pdf/validator.
Constraints: Pure validation helpers returning structured ValidationIssue records.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from packages.docgen.common.images import inspect_image_bytes
from packages.docgen.common.layout import estimate_text_height_pt


class ValidationSeverity(StrEnum):
    """Severity level for document validation issues."""

    error = "error"
    warning = "warning"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Single validation finding reported by a docgen validator."""

    code: str
    message: str
    location: str
    severity: ValidationSeverity = ValidationSeverity.warning


def check_text_overflow(
    text: str,
    *,
    box_width_pt: float,
    box_height_pt: float,
    font_size_pt: float,
    location: str,
    line_height: float = 1.35,
) -> ValidationIssue | None:
    """Return a ValidationIssue if wrapped text exceeds box_height_pt."""
    if not text.strip():
        return None
    needed = estimate_text_height_pt(
        text,
        box_width_pt,
        font_size_pt=font_size_pt,
        line_height=line_height,
    )
    if needed > box_height_pt:
        return ValidationIssue(
            code="TEXT_OVERFLOW",
            message=(
                f"Text needs ~{needed:.1f}pt height but box is {box_height_pt:.1f}pt."
            ),
            location=location,
            severity=ValidationSeverity.warning,
        )
    return None


def check_min_font_size(
    font_size_pt: float,
    *,
    min_pt: float,
    location: str,
) -> ValidationIssue | None:
    """Return a ValidationIssue if font_size_pt is below min_pt."""
    if font_size_pt < min_pt:
        return ValidationIssue(
            code="FONT_TOO_SMALL",
            message=f"Font size {font_size_pt:.1f}pt is below minimum {min_pt:.1f}pt.",
            location=location,
            severity=ValidationSeverity.warning,
        )
    return None


def check_image_ref(
    source: Path | bytes | None,
    *,
    alt_text: str | None,
    location: str,
) -> list[ValidationIssue]:
    """Validate that an image is readable/valid and includes alt text."""
    issues: list[ValidationIssue] = []
    if not alt_text or not alt_text.strip():
        issues.append(
            ValidationIssue(
                code="MISSING_ALT_TEXT",
                message="Image is missing descriptive alt text.",
                location=location,
                severity=ValidationSeverity.warning,
            )
        )
    if source is None:
        issues.append(
            ValidationIssue(
                code="BROKEN_IMAGE",
                message="Image source is None.",
                location=location,
                severity=ValidationSeverity.error,
            )
        )
        return issues

    try:
        raw = source.read_bytes() if isinstance(source, Path) else source
        inspect_image_bytes(raw)
    except (OSError, ValueError) as exc:
        issues.append(
            ValidationIssue(
                code="BROKEN_IMAGE",
                message=f"Image is unreadable or corrupted: {exc}",
                location=location,
                severity=ValidationSeverity.error,
            )
        )
    return issues
