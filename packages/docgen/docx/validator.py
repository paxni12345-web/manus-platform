"""DOCX structural validator: consecutive blank paragraphs, heading skips, alt text.

Callers: docgen/docx/__init__.py, packages/tools/docx_create.
Constraints: Validates both DocSpec blocks and existing python-docx Documents.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from packages.docgen.common.validators import ValidationIssue, ValidationSeverity


@dataclass(slots=True)
class DocValidationResult:
    """Aggregated validation result for a DOCX specification."""

    ok: bool
    issues: list[ValidationIssue] = field(default_factory=list)


def validate_docx_spec(blocks: Sequence[Mapping[str, Any]]) -> DocValidationResult:
    """Check for consecutive empty paragraphs, skipped heading levels, missing alt."""
    issues: list[ValidationIssue] = []
    prev_empty = False
    last_heading_level = 0

    for idx, block in enumerate(blocks, start=1):
        btype = str(block.get("type", "paragraph")).lower()
        loc = f"block:{idx}"

        if btype == "paragraph":
            text = str(block.get("text", "")).strip()
            is_empty = text == ""
            if is_empty and prev_empty:
                issues.append(
                    ValidationIssue(
                        code="CONSECUTIVE_EMPTY_PARAGRAPHS",
                        message="Consecutive empty paragraphs found.",
                        location=loc,
                        severity=ValidationSeverity.warning,
                    )
                )
            prev_empty = is_empty
            continue

        prev_empty = False
        if btype == "heading":
            level = int(block.get("level", 1))
            if last_heading_level > 0 and level > last_heading_level + 1:
                issues.append(
                    ValidationIssue(
                        code="HEADING_LEVEL_SKIP",
                        message=(
                            f"Heading jumps from H{last_heading_level} to H{level}."
                        ),
                        location=loc,
                        severity=ValidationSeverity.warning,
                    )
                )
            last_heading_level = level
        elif btype == "image":
            alt = str(block.get("alt", block.get("caption", ""))).strip()
            if not alt:
                issues.append(
                    ValidationIssue(
                        code="MISSING_ALT_TEXT",
                        message="Image block is missing alt text.",
                        location=loc,
                        severity=ValidationSeverity.warning,
                    )
                )

    has_errors = any(i.severity == ValidationSeverity.error for i in issues)
    return DocValidationResult(ok=not has_errors, issues=issues)
