"""Unit tests for packages/agent_core/quality/rubrics.py."""

from __future__ import annotations

from packages.agent_core.quality.rubrics import RUBRICS, get_rubric


def test_rubrics_cover_all_modes_and_deliverables() -> None:
    expected = {
        "fast",
        "deep",
        "research",
        "wide_research",
        "code",
        "data",
        "browse",
        "slides",
        "report",
        "web",
    }
    assert expected.issubset(RUBRICS.keys())
    for name in expected:
        r = get_rubric(name)
        assert len(r.criteria) >= 2
