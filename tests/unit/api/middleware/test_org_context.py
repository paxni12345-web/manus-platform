"""Unit tests for apps/api/middleware/org_context.py."""

from __future__ import annotations

import pytest

from apps.api.middleware.org_context import OrgContextResolver
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role


def test_org_context_resolver_checks_header_and_membership() -> None:
    """Resolves valid member role and rejects missing header or non-member."""
    memberships = {("org-1", "u1"): Role.admin}
    resolver = OrgContextResolver(
        membership_lookup=lambda org_id, uid: memberships.get((org_id, uid))
    )

    ctx = resolver.resolve(org_id="org-1", user_id="u1")
    assert ctx.role == Role.admin

    with pytest.raises(AppError) as miss:
        resolver.resolve(org_id=None, user_id="u1")
    assert miss.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError) as forb:
        resolver.resolve(org_id="org-1", user_id="u2")
    assert forb.value.code == ErrorCode.AUTH_FORBIDDEN
