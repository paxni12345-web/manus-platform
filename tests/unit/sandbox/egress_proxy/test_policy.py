"""Unit tests for EgressPolicyEngine org/task rules and rate limits."""

from __future__ import annotations

import pytest

from packages.sandbox.egress_proxy.policy import EgressPolicyEngine, EgressPolicyRule


def test_org_deny_takes_effect_immediately_and_task_overrides_org() -> None:
    engine = EgressPolicyEngine()
    engine.set_org_policy(
        EgressPolicyRule(
            policy_id="org-pol",
            org_id="org-1",
            allow_domains=("*.github.com", "pypi.org"),
            deny_domains=("gist.github.com",),
            requests_per_minute=2,
            max_bytes_per_minute=100,
        )
    )

    ok = engine.evaluate(
        org_id="org-1",
        task_id="t-1",
        host="api.github.com",
        port=443,
        estimated_bytes=50,
        now=1000.0,
    )
    assert ok.allowed is True

    denied = engine.evaluate(
        org_id="org-1",
        task_id="t-1",
        host="gist.github.com",
        port=443,
        now=1001.0,
    )
    assert denied.allowed is False
    assert "denied" in denied.reason

    bad_port = engine.evaluate(
        org_id="org-1",
        task_id="t-1",
        host="pypi.org",
        port=22,
        now=1002.0,
    )
    assert bad_port.allowed is False

    # Bandwidth limit check (50 + 60 > 100)
    bw = engine.evaluate(
        org_id="org-1",
        task_id="t-1",
        host="pypi.org",
        port=443,
        estimated_bytes=60,
        now=1003.0,
    )
    assert bw.allowed is False

    # Task override
    engine.set_task_policy(
        EgressPolicyRule(
            policy_id="task-pol",
            org_id="org-1",
            task_id="t-2",
            allow_all_public=True,
        )
    )
    t2 = engine.evaluate(
        org_id="org-1", task_id="t-2", host="example.org", port=80, now=1004.0
    )
    assert t2.allowed is True
    assert t2.policy_id == "task-pol"

    with pytest.raises(ValueError):
        engine.set_task_policy(EgressPolicyRule(policy_id="bad", org_id="org-1"))
