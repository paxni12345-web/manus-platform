"""Unit tests for N-of-M multi-approver workflow."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.enterprise.workflows import ApprovalError, MultiApproverWorkflow


def test_requester_cannot_self_approve() -> None:
    wf = MultiApproverWorkflow()
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    wf.create_request(
        "req-1", "org-1", "key.revoke", "alice", required_approvals=2, now=t0
    )

    with pytest.raises(ApprovalError, match="cannot self-approve"):
        wf.approve("req-1", "alice", now=t0)


def test_n_of_m_approval_and_expiry() -> None:
    wf = MultiApproverWorkflow()
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    wf.create_request(
        "req-1",
        "org-1",
        "key.revoke",
        "alice",
        required_approvals=2,
        ttl_minutes=30,
        now=t0,
    )

    partial = wf.approve("req-1", "bob", now=t0 + timedelta(minutes=5))
    assert partial.state == "pending"

    with pytest.raises(ApprovalError, match="already approved"):
        wf.approve("req-1", "bob", now=t0 + timedelta(minutes=6))

    approved = wf.approve("req-1", "carol", now=t0 + timedelta(minutes=10))
    assert approved.state == "approved"
    assert approved.approvers == ["bob", "carol"]

    wf.create_request(
        "req-2",
        "org-1",
        "export",
        "alice",
        required_approvals=1,
        ttl_minutes=10,
        now=t0,
    )
    with pytest.raises(ApprovalError, match="expired"):
        wf.approve("req-2", "bob", now=t0 + timedelta(minutes=15))
