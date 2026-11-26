"""Creator payout disbursement with KYC, holdback, multi-approver, and idempotency."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

from packages.contracts.marketplace import PayoutStatement, PayoutStatus


class PayoutBlockedError(PermissionError):
    """Raised when KYC, minimum threshold, or multi-approver requirements fail."""


class PayoutProvider(Protocol):
    """Port for external payout rails using provider refs only."""

    def transfer(
        self,
        *,
        provider_account_ref: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> str:
        """Execute a transfer and return the provider payout reference."""


@dataclass
class InMemoryPayoutProvider:
    """Deterministic in-memory payout provider for unit tests."""

    transfers: list[tuple[str, Decimal, str, str]] = field(default_factory=list)

    def transfer(
        self,
        *,
        provider_account_ref: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
    ) -> str:
        self.transfers.append((provider_account_ref, amount, currency, idempotency_key))
        return f"po_{idempotency_key}"


@dataclass
class PayoutService:
    """Disburses creator payouts with KYC, threshold, approval, and idempotency."""

    provider: PayoutProvider
    minimum_payout: Decimal = Decimal("50.00")
    multi_approver_threshold: Decimal = Decimal("1000.00")
    _by_idempotency: dict[str, PayoutStatement] = field(default_factory=dict)

    def execute_payout(
        self,
        statement: PayoutStatement,
        *,
        provider_account_ref: str,
        idempotency_key: str,
    ) -> PayoutStatement:
        """Disburse a PayoutStatement after KYC, holdback, and approval checks."""
        existing = self._by_idempotency.get(idempotency_key)
        if existing is not None:
            return existing

        if not provider_account_ref.strip():
            raise PayoutBlockedError("Provider account reference is required.")
        if not statement.kyc_verified:
            raise PayoutBlockedError("Creator KYC is not verified.")
        if statement.net_amount < self.minimum_payout:
            raise PayoutBlockedError(
                f"Net payout {statement.net_amount} is below {self.minimum_payout}."
            )
        if (
            statement.net_amount >= self.multi_approver_threshold
            and len(set(statement.approvers)) < 2
        ):
            raise PayoutBlockedError(
                "Payouts at or above threshold require at least 2 distinct approvers."
            )

        provider_ref = self.provider.transfer(
            provider_account_ref=provider_account_ref,
            amount=statement.net_amount,
            currency=statement.currency,
            idempotency_key=idempotency_key,
        )
        paid = statement.model_copy(
            update={"provider_ref": provider_ref, "status": PayoutStatus.paid}
        )
        self._by_idempotency[idempotency_key] = paid
        return paid
