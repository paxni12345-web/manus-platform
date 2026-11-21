"""Unit tests for packages/skills/loader.py."""

from __future__ import annotations

from pathlib import Path

from packages.contracts.skill import SkillSource
from packages.skills.loader import SkillLoader


def test_loader_progressive_disclosure_loads_all_10_builtins() -> None:
    builtin_dir = Path("packages/skills/builtin")
    loader = SkillLoader()
    count = loader.load_directory(builtin_dir, SkillSource.builtin)
    assert count == 10

    summaries = loader.get_context_summaries()
    assert len(summaries) == 10
    total_summary_chars = sum(len(s.name) + len(s.description) for s in summaries)
    assert total_summary_chars < 2500

    pptx_body = loader.load_full_body("pptx")
    assert pptx_body is not None
    assert "PPTX Presentation Skill" in pptx_body
