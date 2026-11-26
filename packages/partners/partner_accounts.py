"""Partner account lifecycle and contract registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from packages.contracts.marketplace import PartnerAccount, PartnerStatus


class PartnerNotFoundError(KeyError):
    """Raised when a partner account cannot be found."""


class PartnerInactiveError(PermissionError):
    """Raised when an operation requires an active partner account."""


@dataclass
class PartnerAccountStore:
    """In-memory registry for reseller/partner accounts and contracts."""

    _accounts: dict[str, PartnerAccount] = field(default_factory=dict)

    def create(
        self,
        *,
        org_id: str,
        name: str,
        tier: str = "silver",
        commission_rate: Decimal = Decimal("0.15"),
        contract_ref: str = "",
        status: PartnerStatus = PartnerStatus.onboarding,
    ) -> PartnerAccount:
        """Create and store a new PartnerAccount."""
        account = PartnerAccount(
            org_id=org_id,
            name=name,
            tier=tier,
            commission_rate=commission_rate,
            contract_ref=contract_ref,
            status=status,
        )
        self._accounts[account.id] = account
        return account

    def get(self, partner_id: str) -> PartnerAccount:
        """Fetch a PartnerAccount by ID."""
        acc = self._accounts.get(partner_id)
        if acc is None:
            raise PartnerNotFoundError(f"Partner not found: {partner_id}")
        return acc

    def set_status(self, partner_id: str, status: PartnerStatus) -> PartnerAccount:
        """Transition a partner account's lifecycle status."""
        acc = self.get(partner_id)
        updated = acc.model_copy(update={"status": status})
        self._accounts[partner_id] = updated
        return updated

    def require_active(self, partner_id: str) -> PartnerAccount:
        """Return the partner account only if its status is active."""
        acc = self.get(partner_id)
        if acc.status != PartnerStatus.active:
            raise PartnerInactiveError(
                f"Partner {partner_id} is not active (status={acc.status})"
            )
        return acc
