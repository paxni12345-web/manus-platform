"""Unit tests for packages.skills.catalog.lifecycle."""

from __future__ import annotations

from packages.skills.catalog.lifecycle import LifecycleManager, SkillLifecycleState


def test_lifecycle_auto_disables_low_scoring_skill() -> None:
    mgr = LifecycleManager()
    changed = mgr.evaluate_and_enforce(
        {"good-skill": 0.92, "weak-skill": 0.35},
        min_score=0.6,
    )
    assert len(changed) == 1
    assert changed[0].name == "weak-skill"
    assert changed[0].state == SkillLifecycleState.disabled
    assert mgr.is_active("good-skill") is True
    assert mgr.is_active("weak-skill") is False
