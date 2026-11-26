"""Integration test: support impersonation consent, read-only banner, audit, expiry."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.support_tools.impersonation import ImpersonationManager


@pytest.mark.integration
def test_support_impersonation_audit_readonly_and_expiry() -> None:
    mgr = ImpersonationManager(max_ttl_seconds=1800)
    t0 = datetime(2026, 11, 26, 10, 0, tzinfo=UTC)

    # Cannot start without user consent or emergency override
    with pytest.raises(AppError) as exc_no_consent:
        mgr.start_session(
            support_agent_id="agent-1",
            target_user_id="user-42",
            ticket_id="SUP-1001",
            reason="Inspect failing task",
            user_consented=False,
            emergency_policy_approved=False,
            now=t0,
        )
    assert exc_no_consent.value.code == ErrorCode.AUTH_FORBIDDEN

    session = mgr.start_session(
        support_agent_id="agent-1",
        target_user_id="user-42",
        ticket_id="SUP-1001",
        reason="Inspect failing task",
        ttl_seconds=300,
        user_consented=True,
        now=t0,
    )
    assert session.read_only is True

    # Non-dismissible read-only banner while active
    banner = mgr.get_banner(session.session_id, now=t0 + timedelta(seconds=60))
    assert banner.read_only is True
    assert banner.dismissible is False
    assert banner.remaining_ttl_seconds == 240

    # Read access allowed; write access forbidden
    mgr.assert_access(
        session.session_id, is_write=False, now=t0 + timedelta(seconds=60)
    )
    with pytest.raises(AppError) as exc_write:
        mgr.assert_access(
            session.session_id, is_write=True, now=t0 + timedelta(seconds=60)
        )
    assert exc_write.value.code == ErrorCode.AUTH_FORBIDDEN

    # Expired session rejects further access
    with pytest.raises(AppError) as exc_expired:
        mgr.get_banner(session.session_id, now=t0 + timedelta(seconds=301))
    assert exc_expired.value.code == ErrorCode.AUTH_TOKEN_EXPIRED

    # Immutable audit log recorded the session start
    assert len(mgr.audit_log) == 1
    entry = mgr.audit_log[0]
    assert entry.session_id == session.session_id
    assert entry.support_agent_id == "agent-1"
    assert entry.target_user_id == "user-42"
    assert entry.ticket_id == "SUP-1001"
    assert entry.action == "session_started"
