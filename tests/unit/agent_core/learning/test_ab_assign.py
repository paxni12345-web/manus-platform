"""Unit tests for packages/agent_core/learning/ab_assign.py."""

from __future__ import annotations

from packages.agent_core.learning.ab_assign import assign_ab_variant


def test_ab_assign_is_deterministic_per_user() -> None:
    a1 = assign_ab_variant("user-42", "prompt-v2", variants=("A", "B"))
    a2 = assign_ab_variant("user-42", "prompt-v2", variants=("A", "B"))
    assert a1 == a2
    assert a1.variant in ("A", "B")
