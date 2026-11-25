"""Unit tests for delegated workspace/team administration boundaries."""

from __future__ import annotations

import pytest

from packages.enterprise.workflows import (
    AdminScope,
    DelegatedAdminManager,
    DelegatedScopeError,
)


def test_delegated_admin_cannot_exceed_assigned_scope() -> None:
    mgr = DelegatedAdminManager()
    mgr.grant_scope(
        AdminScope(
            org_id="org-1",
            admin_id="lead-1",
            scope_type="workspace",
            scope_id="ws-eng",
            permissions=frozenset({"workspace:manage", "audit:read"}),
            granted_by="org-owner",
        )
    )

    mgr.enforce_access("org-1", "lead-1", "workspace", "ws-eng", "workspace:manage")

    with pytest.raises(DelegatedScopeError):
        mgr.enforce_access("org-1", "lead-1", "workspace", "ws-fin", "workspace:manage")

    with pytest.raises(DelegatedScopeError):
        mgr.enforce_access("org-1", "lead-1", "workspace", "ws-eng", "key:revoke")
