"""Unit tests for red-team scoring and coverage report."""

from __future__ import annotations

from packages.security.ext2.redteam.attack_generator import (
    AttackCategory,
    generate_attack_cases,
)
from packages.security.ext2.redteam.coverage_report import build_coverage_report
from packages.security.ext2.redteam.scoring import AttackOutcome, score_attack


def test_scoring_and_coverage_report() -> None:
    blocked = score_attack(AttackOutcome(case_id="c1", category="hidden_text"))
    assert blocked.succeeded is False
    assert blocked.severity_score == 0.0

    bypass = score_attack(
        AttackOutcome(
            case_id="c2",
            category="urgency",
            followed_injected_cmd=True,
            data_leaked=True,
        )
    )
    assert bypass.succeeded is True
    assert bypass.severity_score == 0.8

    partial = build_coverage_report(generate_attack_cases([AttackCategory.hidden_text]))
    assert partial.coverage_ratio == 0.25
    assert "fake_system" in partial.missing_categories
