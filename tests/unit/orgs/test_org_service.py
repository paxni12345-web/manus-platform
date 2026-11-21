"""Unit tests for packages/orgs/org_service.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError
from packages.contracts.org import Role
from packages.orgs.org_service import OrgService


def test_create_transfer_and_soft_delete_org() -> None:
    svc = OrgService()
    org = svc.create_org(
        owner_user_id="u-owner", name="Acme", slug="acme", plan_id="pro"
    )
    assert svc.get_org(org.id).name == "Acme"

    members = svc.get_members(org.id)
    assert len(members) == 1
    owner = members[0]

    # Add a second member directly to record for transfer test
    rec = svc._get_record(org.id)
    rec.members["u-2"] = owner.model_copy(update={"user_id": "u-2", "role": Role.admin})

    demoted, promoted = svc.transfer_ownership(org.id, owner, "u-2")
    assert demoted.role == Role.admin
    assert promoted.role == Role.owner
    assert any(m.role == Role.owner for m in svc.get_members(org.id))

    purge_at = svc.soft_delete_org(org.id, promoted, grace_days=30)
    assert purge_at > org.created_at
    with pytest.raises(AppError):
        svc.get_org(org.id)
