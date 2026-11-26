"""Partner-managed customer sub-organizations with strict tenant isolation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from packages.contracts.common import new_ulid, utc_now


class SubOrgAccessError(PermissionError):
    """Raised when a partner attempts to access another partner's sub-org."""


@dataclass(frozen=True)
class SubOrg:
    """Customer organization provisioned and managed by a partner."""

    id: str
    partner_id: str
    name: str
    seat_quota: int
    active: bool = True
    created_at: datetime = field(default_factory=utc_now)


@dataclass
class SubOrgService:
    """Manages customer sub-organizations scoped strictly to their owning partner."""

    _orgs: dict[str, SubOrg] = field(default_factory=dict)

    def create_sub_org(
        self, *, partner_id: str, name: str, seat_quota: int = 10
    ) -> SubOrg:
        """Provision a new sub-org under partner_id."""
        if seat_quota < 1:
            raise ValueError("seat_quota must be >= 1")
        org = SubOrg(
            id=new_ulid(),
            partner_id=partner_id,
            name=name,
            seat_quota=seat_quota,
        )
        self._orgs[org.id] = org
        return org

    def list_for_partner(self, partner_id: str) -> list[SubOrg]:
        """Return only the sub-organizations owned by partner_id."""
        return [o for o in self._orgs.values() if o.partner_id == partner_id]

    def get_for_partner(self, partner_id: str, sub_org_id: str) -> SubOrg:
        """Fetch a sub-org only if owned by partner_id."""
        org = self._orgs.get(sub_org_id)
        if org is None:
            raise KeyError(f"Sub-org not found: {sub_org_id}")
        if org.partner_id != partner_id:
            raise SubOrgAccessError(
                f"Partner {partner_id} cannot access sub-org owned by {org.partner_id}"
            )
        return org

    def update_quota(
        self, *, partner_id: str, sub_org_id: str, seat_quota: int
    ) -> SubOrg:
        """Update seat quota for a partner-owned sub-org."""
        if seat_quota < 1:
            raise ValueError("seat_quota must be >= 1")
        existing = self.get_for_partner(partner_id, sub_org_id)
        updated = SubOrg(
            id=existing.id,
            partner_id=existing.partner_id,
            name=existing.name,
            seat_quota=seat_quota,
            active=existing.active,
            created_at=existing.created_at,
        )
        self._orgs[sub_org_id] = updated
        return updated
