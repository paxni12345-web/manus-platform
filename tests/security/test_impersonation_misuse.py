"""Security test: Rule #22 support impersonation blocks misuse and writes."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.support_tools.impersonation import ImpersonationManager


@pytest.mark.security
def test_impersonation_blocks_missing_reason_ticket_consent_and_excess_ttl() -> None:
    """Starting impersonation without ticket, reason, consent, or valid TTL fails."""
    mgr = ImpersonationManager(max_ttl_seconds=1800)

    with pytest.raises(AppError) as exc_reason:
        mgr.start_session(
            support_agent_id="sup-1",
            target_user_id="usr-1",
            ticket_id="T-100",
            reason="   ",
            user_consented=True,
        )
    assert exc_reason.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError) as exc_ticket:
        mgr.start_session(
            support_agent_id="sup-1",
            target_user_id="usr-1",
            ticket_id="",
            reason="Investigate billing",
            user_consented=True,
        )
    assert exc_ticket.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError) as exc_consent:
        mgr.start_session(
            support_agent_id="sup-1",
            target_user_id="usr-1",
            ticket_id="T-100",
            reason="Investigate billing",
            user_consented=False,
            emergency_policy_approved=False,
        )
    assert exc_consent.value.code == ErrorCode.AUTH_FORBIDDEN

    with pytest.raises(AppError) as exc_ttl:
        mgr.start_session(
            support_agent_id="sup-1",
            target_user_id="usr-1",
            ticket_id="T-100",
            reason="Investigate billing",
            ttl_seconds=3600,
            user_consented=True,
        )
    assert exc_ttl.value.code == ErrorCode.VALIDATION_ERROR


@pytest.mark.security
def test_impersonation_blocks_writes_and_expiry_and_logs_audit() -> None:
    """Impersonation is strictly read-only, non-dismissible, and expires on TTL."""
    t0 = utc_now()
    mgr = ImpersonationManager()
    session = mgr.start_session(
        support_agent_id="sup-1",
        target_user_id="usr-1",
        ticket_id="T-101",
        reason="Read-only diagnostics",
        ttl_seconds=300,
        user_consented=True,
        now=t0,
    )
    banner = mgr.get_banner(
        session.id if hasattr(session, "id") else session.session_id, now=t0
    )
    assert banner.read_only is True
    assert banner.dismissible is False

    with pytest.raises(AppError) as exc_write:
        mgr.assert_access(session.session_id, is_write=True, now=t0)
    assert exc_write.value.code == ErrorCode.AUTH_FORBIDDEN

    with pytest.raises(AppError) as exc_exp:
        mgr.assert_access(
            session.session_id, is_write=False, now=t0 + timedelta(seconds=301)
        )
    assert exc_exp.value.code == ErrorCode.AUTH_TOKEN_EXPIRED
    assert len(mgr.audit_log) == 1
