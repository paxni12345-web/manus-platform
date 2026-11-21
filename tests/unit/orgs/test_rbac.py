"""Unit tests for packages/orgs/rbac.py."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import ROLE_PERMISSIONS, Member, Permission, Role
from packages.orgs.rbac import has_permission, permissions_for_role, require_permission


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("perm", list(Permission))
def test_role_permission_matrix(role: Role, perm: Permission) -> None:
    member = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV", user_id=UserId("u-1"), role=role
    )
    expected = perm in ROLE_PERMISSIONS[role]
    assert has_permission(member, perm) is expected
    assert permissions_for_role(role) == ROLE_PERMISSIONS[role]


def test_viewer_cannot_write_even_on_owned_resource() -> None:
    viewer = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV", user_id=UserId("u-1"), role=Role.viewer
    )
    assert has_permission(viewer, Permission.tasks_read) is True
    assert (
        has_permission(viewer, Permission.tasks_write, resource_owner_id="u-1") is False
    )
    with pytest.raises(AppError) as exc_info:
        require_permission(viewer, Permission.tasks_write, resource_owner_id="u-1")
    assert exc_info.value.code == ErrorCode.ORG_PERMISSION_DENIED


def test_suspended_member_has_no_permissions() -> None:
    suspended = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("u-2"),
        role=Role.owner,
        status="suspended",
    )
    assert has_permission(suspended, Permission.tasks_read) is False
