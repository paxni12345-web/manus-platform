"""Unit tests for packages/orgs/workspace_service.py."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.workspace_service import WorkspaceService


def test_workspace_visibility_restricted_to_shared_members() -> None:
    org_id = "01ARZ3NDEKTSV4RRFFQ69G5FAV"
    alice = Member(org_id=org_id, user_id=UserId("u-alice"), role=Role.member)
    bob = Member(org_id=org_id, user_id=UserId("u-bob"), role=Role.member)
    svc = WorkspaceService()

    private_ws = svc.create_workspace(alice, "Finance", org_wide=False)
    org_ws = svc.create_workspace(alice, "General", org_wide=True)
    svc.add_folder(private_ws.id, alice, "q4-reports")
    svc.share_task(private_ws.id, alice, "task-1")

    assert [w.id for w in svc.list_visible_workspaces(bob)] == [org_ws.id]
    with pytest.raises(AppError) as exc_info:
        svc.get_workspace(private_ws.id, bob)
    assert exc_info.value.code == ErrorCode.ORG_PERMISSION_DENIED

    svc.grant_member_access(private_ws.id, alice, bob.user_id)
    assert len(svc.list_visible_workspaces(bob)) == 2
