"""Unit tests for packages/orgs/sharing.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.sharing import ShareService


def test_share_link_resolve_expiry_and_revocation() -> None:
    org_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    member = Member(org_id=org_id, user_id=UserId("u-1"), role=Role.member)
    svc = ShareService()
    t0 = datetime(2026, 11, 20, 8, 0, tzinfo=UTC)

    link, raw_token = svc.create_share_link(member, "task-123", ttl_hours=24, now=t0)
    resolved = svc.resolve_share_token(raw_token, now=t0 + timedelta(hours=1))
    assert resolved.task_id == "task-123"

    with pytest.raises(AppError) as exp_err:
        svc.resolve_share_token(raw_token, now=t0 + timedelta(hours=25))
    assert exp_err.value.code == ErrorCode.NOT_FOUND_TASK

    svc.revoke_share_link(link.id, member)
    with pytest.raises(AppError) as rev_err:
        svc.resolve_share_token(raw_token, now=t0 + timedelta(hours=2))
    assert rev_err.value.code == ErrorCode.NOT_FOUND_TASK
