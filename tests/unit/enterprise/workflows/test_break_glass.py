"""Unit tests for break-glass emergency access, auditing, and expiry."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.enterprise.workflows import (
    BreakGlassAuditEntry,
    BreakGlassError,
    BreakGlassManager,
)


def test_break_glass_always_audited_alerted_and_expires() -> None:
    alerts: list[BreakGlassAuditEntry] = []
    mgr = BreakGlassManager(max_duration_minutes=120, alert_hook=alerts.append)
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)

    grant = mgr.grant_access(
        "bg-1",
        "org-1",
        "oncall-1",
        "SEV-1 database failover recovery",
        duration_minutes=30,
        now=t0,
    )
    assert grant.active is True
    assert len(alerts) == 1
    assert alerts[0].event == "granted"

    mgr.record_use("bg-1", "unlock_cluster", now=t0 + timedelta(minutes=5))
    assert len(alerts) == 2
    assert mgr.audit_log[-1].event == "used"

    with pytest.raises(BreakGlassError, match="expired"):
        mgr.check_active("bg-1", now=t0 + timedelta(minutes=31))

    assert any(e.event == "expired" for e in mgr.audit_log)
    review = mgr.review_grant("bg-1", "sec-lead", now=t0 + timedelta(hours=2))
    assert review.event == "reviewed"
    assert review.reviewer_id == "sec-lead"
