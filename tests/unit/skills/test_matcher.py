"""Unit tests for packages/skills/matcher.py."""

from __future__ import annotations

from packages.contracts.skill import SkillSource
from packages.skills.loader import SkillSummary
from packages.skills.matcher import SkillMatcher


def test_matcher_ranks_pptx_skill_first_for_slides_prompt() -> None:
    summaries = [
        SkillSummary(
            "docx", "Word document creation", SkillSource.builtin, ("docx", "word")
        ),
        SkillSummary(
            "pptx", "Presentation slides deck", SkillSource.builtin, ("pptx", "slides")
        ),
        SkillSummary(
            "xlsx", "Excel spreadsheet formulas", SkillSource.builtin, ("xlsx", "excel")
        ),
    ]
    matcher = SkillMatcher()
    ranked = matcher.rank("Create a pptx presentation deck with 10 slides", summaries)
    assert ranked
    assert ranked[0].summary.name == "pptx"
