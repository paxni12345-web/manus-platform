"""Unit tests for packages/orgs/member_service.py."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError
from packages.contracts.org import Member, Role
from packages.orgs.member_service import MemberService


def test_cannot_remove_or_demote_last_owner() -> None:
    org_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    owner = Member(org_id=org_id, user_id=UserId("u-owner"), role=Role.owner)
    svc = MemberService([owner])

    member = svc.add_member(org_id, owner, "u-2", role=Role.member)
    assert member.role == Role.member

    with pytest.raises(AppError, match="last active owner"):
        svc.remove_member(org_id, owner, "u-owner")
    with pytest.raises(AppError, match="last active owner"):
        svc.change_role(org_id, owner, "u-owner", Role.admin)

    svc.change_role(org_id, owner, "u-2", Role.owner)
    svc.remove_member(org_id, owner, "u-owner")
    assert len(svc.list_members(org_id)) == 1
