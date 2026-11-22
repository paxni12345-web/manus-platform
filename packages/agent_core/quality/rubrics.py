"""Mode-aligned quality rubrics for pre-finish self-check evaluation.

Callers: agent_core/quality/self_check.py, agent_core/finish_validator.py.
Constraints: Covers all base and extended modes (fast, deep, research, code, data,
browse, wide_research) plus deliverable kinds (report, slides, web).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class QualityRubric:
    """Criteria checklist used to judge task output quality before finish."""

    name: str
    criteria: tuple[str, ...]
    require_citations: bool = False
    require_tests_pass: bool = False


RUBRICS: Final[dict[str, QualityRubric]] = {
    "fast": QualityRubric(
        name="fast",
        criteria=(
            "Directly answers the user's request",
            "No fabricated facts or unverified file paths",
        ),
    ),
    "deep": QualityRubric(
        name="deep",
        criteria=(
            "Complete coverage of all sub-questions",
            "Verified deliverables and clear structure",
            "Claims backed by observed tool outputs",
        ),
        require_citations=True,
    ),
    "research": QualityRubric(
        name="research",
        criteria=(
            "All factual claims have verifiable source citations",
            "Key figures cross-checked across multiple sources",
            "Balanced synthesis with explicit limitations",
        ),
        require_citations=True,
    ),
    "wide_research": QualityRubric(
        name="wide_research",
        criteria=(
            "Every target item covered or failure explicitly reported",
            "Deduplicated table with source URL on every row",
        ),
        require_citations=True,
    ),
    "code": QualityRubric(
        name="code",
        criteria=(
            "Code compiles/lints cleanly and adheres to repo style",
            "Relevant unit tests executed and passing after final edit",
        ),
        require_tests_pass=True,
    ),
    "data": QualityRubric(
        name="data",
        criteria=(
            "Schema profiled before analysis",
            "Calculations verified and charts/tables match data",
        ),
    ),
    "browse": QualityRubric(
        name="browse",
        criteria=(
            "Observed page content matches reported claims",
            "No CAPTCHA/anti-bot bypass attempted",
        ),
        require_citations=True,
    ),
    "slides": QualityRubric(
        name="slides",
        criteria=(
            "Readable font sizes (>= 18pt) and concise bullets",
            "No text overflow and all images have alt text",
        ),
    ),
    "report": QualityRubric(
        name="report",
        criteria=(
            "Clear executive summary and structured headings",
            "Every factual claim cites a recorded source",
        ),
        require_citations=True,
    ),
    "web": QualityRubric(
        name="web",
        criteria=(
            "Responsive layout, accessible semantics, zero console errors",
            "Verified with build/typecheck",
        ),
    ),
}


def get_rubric(mode_or_kind: str | None = None) -> QualityRubric:
    """Return the QualityRubric for mode_or_kind, falling back to 'fast'."""
    key = (mode_or_kind or "fast").strip().lower()
    return RUBRICS.get(key, RUBRICS["fast"])
