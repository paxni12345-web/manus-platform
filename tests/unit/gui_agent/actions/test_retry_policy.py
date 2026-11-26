"""Unit tests for `packages.gui_agent.actions.retry_policy`."""

from __future__ import annotations

from packages.gui_agent.actions.retry_policy import RetryMethod, RetryPolicy


def test_retry_policy_escalates_and_caps_per_method() -> None:
    policy = RetryPolicy(max_attempts_per_method=2)
    methods: list[RetryMethod | None] = []
    for _ in range(7):
        decision = policy.next_attempt()
        methods.append(decision.method if decision.should_retry else None)

    assert methods == [
        RetryMethod.a11y,
        RetryMethod.a11y,
        RetryMethod.coordinate,
        RetryMethod.coordinate,
        RetryMethod.shortcut,
        RetryMethod.shortcut,
        None,
    ]
    assert policy.attempts_for(RetryMethod.a11y) == 2
