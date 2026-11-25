"""Unit tests for packages.channels.line_ext.broadcast_planner."""

from __future__ import annotations

from packages.channels.line_ext.broadcast_planner import QuotaStatus, plan_broadcast


def test_broadcast_planner_warns_when_exceeding_quota() -> None:
    quota = QuotaStatus(monthly_limit=1000, used_count=900)
    plan = plan_broadcast("broadcast", estimated_recipients=250, quota=quota)
    assert plan.within_quota is False
    assert plan.requires_approval is True
    assert plan.warning is not None and "exceed remaining quota" in plan.warning

    approved = plan_broadcast(
        "narrowcast", estimated_recipients=50, quota=quota, approved=True
    )
    assert approved.within_quota is True
    assert approved.requires_approval is False
