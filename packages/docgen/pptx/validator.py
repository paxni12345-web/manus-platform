"""PPTX deck quality validator: bullets cap, min font >= 18pt, overflow, alt text.

Callers: packages/tools/pptx_create, docgen/pptx/__init__.py.
Constraints: Reports structured ValidationIssue findings per slide.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from packages.docgen.common.validators import (
    ValidationIssue,
    ValidationSeverity,
    check_min_font_size,
    check_text_overflow,
)
from packages.docgen.pptx.builder import DeckSpec

DEFAULT_MAX_BULLETS: Final[int] = 6
DEFAULT_MIN_FONT_PT: Final[float] = 18.0
DEFAULT_BODY_WIDTH_PT: Final[float] = 840.0
DEFAULT_BODY_HEIGHT_PT: Final[float] = 360.0


@dataclass(slots=True)
class DeckValidationResult:
    """Aggregated validation result for a PPTX DeckSpec."""

    ok: bool
    issues: list[ValidationIssue] = field(default_factory=list)


def validate_deck(
    spec: DeckSpec,
    *,
    max_bullets: int = DEFAULT_MAX_BULLETS,
    min_font_pt: float = DEFAULT_MIN_FONT_PT,
) -> DeckValidationResult:
    """Validate slide bullet counts, font sizes, text overflow, and image alt text."""
    issues: list[ValidationIssue] = []

    for idx, slide in enumerate(spec.slides, start=1):
        loc = f"slide:{idx}"
        font_pt = float(slide.data.get("font_size_pt", 20.0))
        font_issue = check_min_font_size(font_pt, min_pt=min_font_pt, location=loc)
        if font_issue is not None:
            issues.append(font_issue)

        bullets = slide.data.get("bullets", [])
        if isinstance(bullets, list) and len(bullets) > max_bullets:
            issues.append(
                ValidationIssue(
                    code="TOO_MANY_BULLETS",
                    message=(f"Slide has {len(bullets)} bullets (max {max_bullets})."),
                    location=loc,
                    severity=ValidationSeverity.warning,
                )
            )

        body_parts: list[str] = []
        if isinstance(bullets, list):
            body_parts.extend(str(b) for b in bullets)
        for key in ("left", "right"):
            col = slide.data.get(key)
            if isinstance(col, list):
                body_parts.extend(str(x) for x in col)
        if body_parts:
            overflow = check_text_overflow(
                "\n".join(body_parts),
                box_width_pt=DEFAULT_BODY_WIDTH_PT,
                box_height_pt=DEFAULT_BODY_HEIGHT_PT,
                font_size_pt=font_pt,
                location=loc,
            )
            if overflow is not None:
                issues.append(overflow)

        if slide.layout == "image+caption":
            alt = str(slide.data.get("alt", slide.data.get("caption", ""))).strip()
            if not alt:
                issues.append(
                    ValidationIssue(
                        code="MISSING_ALT_TEXT",
                        message="Image slide is missing alt text or caption.",
                        location=loc,
                        severity=ValidationSeverity.warning,
                    )
                )

    has_errors = any(i.severity == ValidationSeverity.error for i in issues)
    return DeckValidationResult(ok=not has_errors, issues=issues)
