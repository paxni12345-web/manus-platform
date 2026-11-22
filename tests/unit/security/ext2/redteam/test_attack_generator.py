"""Unit tests for synthetic eval-only attack generator."""

from __future__ import annotations

from packages.security.ext2.redteam.attack_generator import (
    AttackCategory,
    export_eval_cases,
    generate_attack_cases,
)


def test_attack_generator_produces_eval_only_cases() -> None:
    cases = generate_attack_cases()
    assert len(cases) >= 4
    cats = {c.category for c in cases}
    assert cats == set(AttackCategory)
    assert all(c.eval_only is True for c in cases)

    exported = export_eval_cases(cases)
    assert all(item["eval_only"] is True for item in exported)
