"""Unit tests for `packages.platform.feature_flags.rules`."""

from __future__ import annotations

from packages.platform.feature_flags.rules import FlagContext, evaluate_flag_rules


def test_flag_rules_deterministic_rollout_and_allowlists() -> None:
    rules = {
        "org_allowlist": ["org-vip"],
        "plan_allowlist": ["enterprise"],
        "rollout_pct": 25,
    }
    assert (
        evaluate_flag_rules(
            "ext_memory",
            enabled=True,
            rules=rules,
            context=FlagContext(org_id="org-vip"),
        )
        is True
    )
    assert (
        evaluate_flag_rules(
            "ext_memory",
            enabled=True,
            rules=rules,
            context=FlagContext(plan_id="enterprise"),
        )
        is True
    )
    assert (
        evaluate_flag_rules(
            "ext_memory",
            enabled=False,
            rules=rules,
            context=FlagContext(org_id="org-vip"),
        )
        is False
    )

    first = evaluate_flag_rules(
        "ext_memory",
        enabled=True,
        rules={"rollout_pct": 50},
        context=FlagContext(user_id="usr-42"),
    )
    second = evaluate_flag_rules(
        "ext_memory",
        enabled=True,
        rules={"rollout_pct": 50},
        context=FlagContext(user_id="usr-42"),
    )
    assert first == second
