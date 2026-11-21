"""Unit tests for packages/orgs/invitation_service.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.invitation_service import InvitationService


def test_invitation_single_use_expiry_and_email_match() -> None:
    org_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    admin = Member(org_id=org_id, user_id=UserId("u-admin"), role=Role.admin)
    svc = InvitationService(ttl_days=7)
    t0 = datetime(2026, 11, 20, 8, 0, tzinfo=UTC)

    inv, raw_token = svc.create_invitation(org_id, admin, "Alice@Example.com", now=t0)
    assert raw_token not in inv.token_hash

    with pytest.raises(AppError) as email_err:
        svc.accept_invitation(
            raw_token, "u-alice", "bob@example.com", now=t0 + timedelta(hours=1)
        )
    assert email_err.value.code == ErrorCode.ORG_INVITATION_INVALID

    member = svc.accept_invitation(
        raw_token, "u-alice", "alice@example.com", now=t0 + timedelta(hours=1)
    )
    assert member.user_id == "u-alice"

    with pytest.raises(AppError) as reuse_err:
        svc.accept_invitation(
            raw_token, "u-alice", "alice@example.com", now=t0 + timedelta(hours=2)
        )
    assert reuse_err.value.code == ErrorCode.ORG_INVITATION_INVALID

    _, expired_token = svc.create_invitation(org_id, admin, "late@example.com", now=t0)
    with pytest.raises(AppError) as exp_err:
        svc.accept_invitation(
            expired_token, "u-late", "late@example.com", now=t0 + timedelta(days=8)
        )
    assert exp_err.value.code == ErrorCode.ORG_INVITATION_INVALID
