"""Verify requested format constraints (word count, sections, headings, language).

Callers: Verification pipeline, deterministic format checker.
Constraints: Pure stdlib + pydantic + contracts; zero agent_core runtime or DB imports.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.verify import CheckOutcome, CheckResult

_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$", re.MULTILINE)
_SLIDE_SEP_RE = re.compile(r"(?:^|\n)\s*---\s*(?:\n|$)|^\s*Slide\s+\d+", re.MULTILINE)
_THAI_CHAR_RE = re.compile(r"[\u0E00-\u0E7F]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_EN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")
_THAI_RUN_RE = re.compile(r"[\u0E00-\u0E7F]+")


class FormatSpec(BaseModel):
    """Requested format constraints for a report or slide deck."""

    model_config = ConfigDict(frozen=True)

    min_words: int | None = Field(default=None, ge=0)
    max_words: int | None = Field(default=None, ge=0)
    exact_sections: int | None = Field(default=None, ge=1)
    min_sections: int | None = Field(default=None, ge=1)
    max_sections: int | None = Field(default=None, ge=1)
    required_headings: list[str] = Field(default_factory=list)
    expected_language: Literal["th", "en", "mixed"] | None = None


class FormatViolation(BaseModel):
    """Single failing format constraint."""

    model_config = ConfigDict(frozen=True)

    constraint: str
    expected: str
    actual: str
    message: str


def count_words(text: str) -> int:
    """Count words across English tokens and Thai character runs (~5 chars/word)."""
    en_words = len(_EN_WORD_RE.findall(text))
    thai_words = sum(max(1, len(run) // 5) for run in _THAI_RUN_RE.findall(text))
    return en_words + thai_words


def count_sections(text: str) -> int:
    """Count markdown headings or slide separators."""
    headings = _HEADING_RE.findall(text)
    if headings:
        return len(headings)
    seps = _SLIDE_SEP_RE.findall(text)
    if seps:
        return len(seps) + (
            1 if text.strip() and not text.lstrip().startswith("---") else 0
        )
    return 1 if text.strip() else 0


def detect_language(text: str) -> Literal["th", "en", "mixed"]:
    """Detect whether text is primarily Thai, English, or mixed."""
    thai_count = len(_THAI_CHAR_RE.findall(text))
    latin_count = len(_LATIN_CHAR_RE.findall(text))
    total = thai_count + latin_count
    if total == 0:
        return "en"
    thai_ratio = thai_count / total
    if thai_ratio >= 0.7:
        return "th"
    if thai_ratio <= 0.2:
        return "en"
    return "mixed"


def check_format(
    text: str,
    spec: FormatSpec,
    *,
    criterion_id: str = "format_check",
) -> tuple[list[FormatViolation], CheckResult]:
    """Validate text against FormatSpec and return violations plus CheckResult."""
    violations: list[FormatViolation] = []
    words = count_words(text)
    sections = count_sections(text)

    if spec.min_words is not None and words < spec.min_words:
        violations.append(
            FormatViolation(
                constraint="min_words",
                expected=f">= {spec.min_words}",
                actual=str(words),
                message=f"Word count {words} is below minimum {spec.min_words}.",
            )
        )
    if spec.max_words is not None and words > spec.max_words:
        violations.append(
            FormatViolation(
                constraint="max_words",
                expected=f"<= {spec.max_words}",
                actual=str(words),
                message=f"Word count {words} exceeds maximum {spec.max_words}.",
            )
        )
    if spec.exact_sections is not None and sections != spec.exact_sections:
        violations.append(
            FormatViolation(
                constraint="exact_sections",
                expected=str(spec.exact_sections),
                actual=str(sections),
                message=(
                    f"Expected {spec.exact_sections} sections/slides, found {sections}."
                ),
            )
        )
    if spec.min_sections is not None and sections < spec.min_sections:
        violations.append(
            FormatViolation(
                constraint="min_sections",
                expected=f">= {spec.min_sections}",
                actual=str(sections),
                message=(
                    f"Section count {sections} is below minimum {spec.min_sections}."
                ),
            )
        )
    if spec.max_sections is not None and sections > spec.max_sections:
        violations.append(
            FormatViolation(
                constraint="max_sections",
                expected=f"<= {spec.max_sections}",
                actual=str(sections),
                message=(
                    f"Section count {sections} exceeds maximum {spec.max_sections}."
                ),
            )
        )

    if spec.required_headings:
        headings_lower = [h.strip().lower() for h in _HEADING_RE.findall(text)]
        lines_lower = [
            line.strip().lower() for line in text.splitlines() if line.strip()
        ]
        for req_heading in spec.required_headings:
            target = req_heading.strip().lower()
            found = any(target in h for h in headings_lower) or any(
                target == line for line in lines_lower
            )
            if not found:
                violations.append(
                    FormatViolation(
                        constraint="required_heading",
                        expected=req_heading,
                        actual="missing",
                        message=f"Required heading '{req_heading}' is missing.",
                    )
                )

    if spec.expected_language is not None:
        actual_lang = detect_language(text)
        if actual_lang != spec.expected_language:
            violations.append(
                FormatViolation(
                    constraint="expected_language",
                    expected=spec.expected_language,
                    actual=actual_lang,
                    message=(
                        f"Expected language '{spec.expected_language}', "
                        f"detected '{actual_lang}'."
                    ),
                )
            )

    if violations:
        result = CheckResult(
            criterion_id=criterion_id,
            checker="format_checks",
            outcome=CheckOutcome.fail,
            reason=f"{len(violations)} format constraint(s) failed: "
            + "; ".join(v.message for v in violations[:3]),
            confidence=1.0,
        )
    else:
        result = CheckResult(
            criterion_id=criterion_id,
            checker="format_checks",
            outcome=CheckOutcome.pass_,
            reason=(
                f"All format constraints passed ({words} words, {sections} sections)."
            ),
            confidence=1.0,
        )
    return violations, result


__all__ = [
    "FormatSpec",
    "FormatViolation",
    "check_format",
    "count_sections",
    "count_words",
    "detect_language",
]
