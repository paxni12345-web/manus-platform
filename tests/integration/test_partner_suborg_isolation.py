"""Integration test: partner sub-org isolation and scoped partner API access."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.marketplace import PartnerStatus
from packages.partners.partner_accounts import PartnerAccountStore, PartnerInactiveError
from packages.partners.partner_api import PartnerApiAuthError, PartnerApiGateway
from packages.partners.sub_orgs import SubOrgAccessError, SubOrgService


@pytest.mark.integration
def test_partner_suborg_isolation_across_partners_and_orgs() -> None:
    accounts = PartnerAccountStore()
    p1 = accounts.create(
        org_id="org-partner-1",
        name="Alpha Reseller",
        commission_rate=Decimal("0.15"),
        status=PartnerStatus.onboarding,
    )
    p2 = accounts.create(
        org_id="org-partner-2",
        name="Beta Reseller",
        commission_rate=Decimal("0.20"),
        status=PartnerStatus.active,
    )

    with pytest.raises(PartnerInactiveError):
        accounts.require_active(p1.id)

    p1 = accounts.set_status(p1.id, PartnerStatus.active)
    assert accounts.require_active(p1.id).status == PartnerStatus.active

    sub_orgs = SubOrgService()
    p1_child = sub_orgs.create_sub_org(
        partner_id=p1.id, name="Acme SubOrg", seat_quota=25
    )
    p2_child = sub_orgs.create_sub_org(
        partner_id=p2.id, name="Globex SubOrg", seat_quota=15
    )

    assert [o.id for o in sub_orgs.list_for_partner(p1.id)] == [p1_child.id]
    assert [o.id for o in sub_orgs.list_for_partner(p2.id)] == [p2_child.id]

    # Cross-partner access is rejected
    with pytest.raises(SubOrgAccessError):
        sub_orgs.get_for_partner(p1.id, p2_child.id)

    # Scoped Partner API enforces tenant isolation & scope checks
    gateway = PartnerApiGateway(sub_orgs=sub_orgs)
    p1_read_key, _ = gateway.issue_key(
        partner_id=p1.id, scopes=frozenset({"orgs:read"})
    )
    p1_write_key, _ = gateway.issue_key(
        partner_id=p1.id, scopes=frozenset({"orgs:read", "quotas:write"})
    )

    assert [o.id for o in gateway.list_orgs(p1_read_key)] == [p1_child.id]
    with pytest.raises(PartnerApiAuthError, match="quotas:write"):
        gateway.set_org_quota(p1_read_key, sub_org_id=p1_child.id, seat_quota=50)

    updated = gateway.set_org_quota(p1_write_key, sub_org_id=p1_child.id, seat_quota=50)
    assert updated.seat_quota == 50

    with pytest.raises(SubOrgAccessError):
        gateway.set_org_quota(p1_write_key, sub_org_id=p2_child.id, seat_quota=99)
