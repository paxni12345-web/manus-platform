"""Unit tests for partner sub-organization scoping and isolation."""

from __future__ import annotations

import pytest

from packages.partners.sub_orgs import SubOrgAccessError, SubOrgService


def test_partner_sees_only_own_sub_orgs() -> None:
    svc = SubOrgService()
    org_a = svc.create_sub_org(partner_id="partner-a", name="Acme TH", seat_quota=20)
    org_b = svc.create_sub_org(partner_id="partner-b", name="Beta Corp", seat_quota=15)

    assert svc.list_for_partner("partner-a") == [org_a]
    assert svc.list_for_partner("partner-b") == [org_b]

    with pytest.raises(SubOrgAccessError):
        svc.get_for_partner("partner-a", org_b.id)

    with pytest.raises(SubOrgAccessError):
        svc.update_quota(partner_id="partner-a", sub_org_id=org_b.id, seat_quota=50)

    updated = svc.update_quota(
        partner_id="partner-a", sub_org_id=org_a.id, seat_quota=30
    )
    assert updated.seat_quota == 30
