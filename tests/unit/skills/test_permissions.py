"""Unit tests for packages/skills/permissions.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillPermissions
from packages.skills.permissions import (
    check_skill_permissions,
    require_skill_permissions,
)


def test_elevated_permissions_require_user_approval_and_org_policy() -> None:
    perms = SkillPermissions(tools=["web_fetch"], network=["api.github.com"])
    policy = OrgPolicy(allowed_tools=["web_fetch"], allowed_domains=["api.github.com"])

    pending = check_skill_permissions(perms, policy, user_approved=False)
    assert pending.allowed is False
    assert pending.requires_approval is True

    approved = check_skill_permissions(perms, policy, user_approved=True)
    assert approved.allowed is True

    denied_policy = OrgPolicy(allowed_tools=["file_read"], allowed_domains=[])
    with pytest.raises(AppError) as exc_info:
        require_skill_permissions(perms, denied_policy, user_approved=True)
    assert exc_info.value.code == ErrorCode.SKILL_POLICY_REJECTED
