"""Unit tests for Organization, Member, RBAC Permission, Invitation, and OrgPolicy.

Target: packages/contracts/org.py.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_ulid, new_user_id, utc_now
from packages.contracts.org import (
    Invitation,
    Member,
    Organization,
    OrgPolicy,
    Permission,
    Role,
)


def test_empty_org_policy_resolves_to_safe_defaults() -> None:
    """Empty OrgPolicy denies unrestricted tools/domains and requires high approval."""
    policy = OrgPolicy()
    assert policy.version == 1
    assert policy.retention_days == 90
    assert policy.require_approval_for == ["high"]
    assert policy.is_tool_allowed("shell_exec") is False
    assert policy.is_domain_allowed("example.com") is False

    custom = OrgPolicy(
        allowed_tools=["web_search", "shell_exec"],
        denied_tools=["shell_exec"],
        allowed_domains=["Example.COM"],
        max_budget_per_task=Decimal("5.00"),
    )
    assert custom.is_tool_allowed("web_search") is True
    assert custom.is_tool_allowed("shell_exec") is False
    assert custom.is_domain_allowed("example.com") is True


def test_member_rbac_and_org_models() -> None:
    """Member permission checks respect role and suspended status."""
    org = Organization(
        id=new_ulid(),
        name="Acme Corp",
        slug="acme-corp",
        created_at=utc_now(),
    )
    viewer = Member(org_id=org.id, user_id=new_user_id(), role=Role.viewer)
    assert viewer.has_permission(Permission.tasks_read) is True
    assert viewer.has_permission(Permission.tasks_write) is False

    suspended_owner = Member(
        org_id=org.id,
        user_id=new_user_id(),
        role=Role.owner,
        status="suspended",
    )
    assert suspended_owner.has_permission(Permission.org_manage) is False

    invite = Invitation(
        id=new_ulid(),
        org_id=org.id,
        email="alice@example.com",
        role=Role.admin,
        expires_at=utc_now(),
        token_hash="sha256-hash",
    )
    assert invite.role == Role.admin

    with pytest.raises(ValidationError):
        Organization(
            id=new_ulid(),
            name="Bad",
            slug="Invalid Slug!",
            created_at=utc_now(),
        )
