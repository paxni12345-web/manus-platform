"""Unit tests for packages/orgs/sso/enforcement.py."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.sso.enforcement import SsoEnforcementService


def test_enforced_sso_blocks_personal_oauth_and_allows_owner_break_glass() -> None:
    svc = SsoEnforcementService()
    owner = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-owner"),
        role=Role.owner,
        status="active",
    )
    member = Member(
        org_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        user_id=UserId("user-member"),
        role=Role.member,
        status="active",
    )

    svc.check_login_allowed("org-1", member=member, auth_method="google_oauth")

    svc.set_enforced("org-1", owner, True)
    assert svc.is_enforced("org-1")

    with pytest.raises(AppError) as exc:
        svc.check_login_allowed("org-1", member=member, auth_method="google_oauth")
    assert exc.value.code == ErrorCode.AUTH_FORBIDDEN

    # Non-owner cannot use break-glass
    with pytest.raises(AppError) as exc_bg:
        svc.check_login_allowed(
            "org-1", member=member, auth_method="password", break_glass=True
        )
    assert exc_bg.value.code == ErrorCode.AUTH_FORBIDDEN

    # SSO login succeeds for member
    svc.check_login_allowed("org-1", member=member, auth_method="oidc")

    # Owner break-glass succeeds when SSO IdP is down
    svc.check_login_allowed(
        "org-1", member=owner, auth_method="password", break_glass=True
    )
