"""Unit tests for scoped partner API keys and cross-org isolation."""

from __future__ import annotations

import pytest

from packages.partners.partner_api import PartnerApiAuthError, PartnerApiGateway
from packages.partners.sub_orgs import SubOrgAccessError, SubOrgService


def test_partner_api_key_cannot_access_other_partner_org() -> None:
    sub_orgs = SubOrgService()
    org_a = sub_orgs.create_sub_org(partner_id="p-a", name="Org A", seat_quota=10)
    org_b = sub_orgs.create_sub_org(partner_id="p-b", name="Org B", seat_quota=10)

    api = PartnerApiGateway(sub_orgs=sub_orgs)
    key_a, _ = api.issue_key(
        partner_id="p-a", scopes=frozenset({"orgs:read", "quotas:write"})
    )
    key_read_only, _ = api.issue_key(partner_id="p-a", scopes=frozenset({"orgs:read"}))

    assert api.list_orgs(key_a) == [org_a]

    with pytest.raises(SubOrgAccessError):
        api.set_org_quota(key_a, sub_org_id=org_b.id, seat_quota=99)

    with pytest.raises(PartnerApiAuthError, match="quotas:write"):
        api.set_org_quota(key_read_only, sub_org_id=org_a.id, seat_quota=25)

    updated = api.set_org_quota(key_a, sub_org_id=org_a.id, seat_quota=25)
    assert updated.seat_quota == 25
