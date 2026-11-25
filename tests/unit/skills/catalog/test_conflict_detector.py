"""Unit tests for packages.skills.catalog.conflict_detector."""

from __future__ import annotations

from packages.contracts.skill import SkillManifest
from packages.skills.catalog.conflict_detector import detect_trigger_conflicts


def _mk(name: str, triggers: list[str]) -> SkillManifest:
    return SkillManifest(
        name=name,
        description="Valid skill description for conflict testing.",
        triggers=triggers,
        sha256="b" * 64,
    )


def test_detect_trigger_conflicts_flags_overlapping_skills() -> None:
    manifests = [
        _mk("skill-alpha", ["parse invoice", "extract pdf"]),
        _mk("skill-beta", ["Parse Invoice", "summarize receipt"]),
        _mk("skill-gamma", ["deploy kubernetes", "helm chart"]),
    ]
    conflicts = detect_trigger_conflicts(manifests)
    assert len(conflicts) == 1
    assert conflicts[0].skill_a == "skill-alpha"
    assert conflicts[0].skill_b == "skill-beta"
    assert "parse invoice" in conflicts[0].overlapping_triggers
