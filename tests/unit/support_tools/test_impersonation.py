"""Unit tests for Rule #22 read-only support impersonation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.errors import AppError
from packages.support_tools.impersonation import ImpersonationManager


def test_impersonation_requires_reason_ticket_consent_and_is_read_only() -> None:
    mgr = ImpersonationManager(max_ttl_seconds=1800)
    now = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)

    with pytest.raises(AppError):
        mgr.start_session(
            support_agent_id="agent-1",
            target_user_id="user-1",
            ticket_id="SUP-100",
            reason="",
            user_consented=True,
        )

    with pytest.raises(AppError):
        mgr.start_session(
            support_agent_id="agent-1",
            target_user_id="user-1",
            ticket_id="SUP-100",
            reason="Debug",
            user_consented=False,
            emergency_policy_approved=False,
        )

    session = mgr.start_session(
        support_agent_id="agent-1",
        target_user_id="user-1",
        ticket_id="SUP-100",
        reason="Investigate failed billing sync",
        ttl_seconds=600,
        user_consented=True,
        now=now,
    )
    banner = mgr.get_banner(session.session_id, now=now + timedelta(seconds=120))
    assert banner.dismissible is False
    assert banner.read_only is True
    assert banner.remaining_ttl_seconds == 480
    assert len(mgr.audit_log) == 1

    mgr.assert_access(session.session_id, is_write=False, now=now)
    with pytest.raises(AppError):
        mgr.assert_access(session.session_id, is_write=True, now=now)

    with pytest.raises(AppError):
        mgr.get_banner(session.session_id, now=now + timedelta(seconds=601))
