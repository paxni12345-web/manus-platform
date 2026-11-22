"""Integration test: organization RBAC role x permission matrix."""

from __future__ import annotations

import pytest

from packages.contracts.common import new_ulid, new_user_id
from packages.contracts.org import Member, Permission, Role


@pytest.mark.integration
def test_org_rbac_role_permission_matrix() -> None:
    oid = new_ulid()
    owner = Member(org_id=oid, user_id=new_user_id(), role=Role.owner)
    admin = Member(org_id=oid, user_id=new_user_id(), role=Role.admin)
    member = Member(org_id=oid, user_id=new_user_id(), role=Role.member)
    viewer = Member(org_id=oid, user_id=new_user_id(), role=Role.viewer)

    assert owner.has_permission(Permission.org_manage) is True
    assert admin.has_permission(Permission.org_manage) is False
    assert admin.has_permission(Permission.policy_manage) is True
    assert member.has_permission(Permission.tasks_write) is True
    assert member.has_permission(Permission.members_manage) is False
    assert viewer.has_permission(Permission.tasks_read) is True
    assert viewer.has_permission(Permission.tasks_write) is False
