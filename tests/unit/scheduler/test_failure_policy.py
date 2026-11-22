"""Unit tests for FailurePolicy auto-pause threshold."""

from __future__ import annotations

from packages.scheduler.failure_policy import FailurePolicy


def test_failure_policy_pauses_at_n_consecutive_failures_and_resets() -> None:
    policy = FailurePolicy(max_consecutive_failures=3)
    assert policy.record_failure("s1") is False
    assert policy.record_failure("s1") is False
    policy.record_success("s1")
    assert policy.consecutive_failures("s1") == 0

    assert policy.record_failure("s1") is False
    assert policy.record_failure("s1") is False
    assert policy.record_failure("s1") is True
