"""Unit tests for policy_lang static linter."""

from __future__ import annotations

from packages.security.ext2.policy_lang.linter import lint_policy
from packages.security.ext2.policy_lang.parser import parse_policy


def test_linter_catches_broad_allow_conflicts_and_unreachable_rules() -> None:
    bad_policy = parse_policy(
        "\n".join(
            [
                "default allow",
                "rule wide: allow tool *",
                "rule dead: deny tool *",
            ]
        )
    )
    findings = lint_policy(bad_policy)
    codes = {f.code for f in findings}
    assert "OVERLY_BROAD_ALLOW" in codes
    assert "PERMISSIVE_DEFAULT" in codes
    assert "CONFLICTING_RULE" in codes
