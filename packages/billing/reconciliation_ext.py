"""Multi-provider payment reconciliation (Stripe, PromptPay, external gateways).

Callers: Finance reconciliation jobs and ops audit dashboards.
Constraints: Reports discrepancies only; NEVER auto-adjusts ledger or balances.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class DiscrepancyKind(StrEnum):
    """Categories of reconciliation mismatches between internal and provider records."""

    missing_internal = "missing_internal"
    missing_provider = "missing_provider"
    amount_mismatch = "amount_mismatch"
    currency_mismatch = "currency_mismatch"
    status_mismatch = "status_mismatch"


@dataclass(frozen=True, slots=True)
class InternalPaymentRecord:
    """Internal platform payment/invoice record."""

    provider: str
    provider_ref: str
    amount: Decimal
    currency: str
    status: str


@dataclass(frozen=True, slots=True)
class ProviderSettlementRecord:
    """External payment provider settlement record."""

    provider: str
    provider_ref: str
    amount: Decimal
    currency: str
    status: str


@dataclass(frozen=True, slots=True)
class ReconciliationDiscrepancy:
    """Reported discrepancy requiring human/finance review (never auto-adjusted)."""

    provider: str
    provider_ref: str
    kind: DiscrepancyKind
    internal_amount: Decimal | None = None
    provider_amount: Decimal | None = None
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ReconciliationReport:
    """Summary of multi-provider reconciliation."""

    matched_count: int
    discrepancies: tuple[ReconciliationDiscrepancy, ...]


def reconcile_payments(
    internal_records: Sequence[InternalPaymentRecord],
    provider_records: Sequence[ProviderSettlementRecord],
) -> ReconciliationReport:
    """Compare internal vs provider records and report discrepancies only."""
    internal_map = {(r.provider.lower(), r.provider_ref): r for r in internal_records}
    provider_map = {(r.provider.lower(), r.provider_ref): r for r in provider_records}

    all_keys = sorted(set(internal_map.keys()) | set(provider_map.keys()))
    discrepancies: list[ReconciliationDiscrepancy] = []
    matched = 0

    for key in all_keys:
        provider, ref = key
        internal = internal_map.get(key)
        external = provider_map.get(key)
        if internal is None and external is not None:
            discrepancies.append(
                ReconciliationDiscrepancy(
                    provider=provider,
                    provider_ref=ref,
                    kind=DiscrepancyKind.missing_internal,
                    provider_amount=external.amount,
                    detail="Present in provider settlement but missing internally",
                )
            )
            continue
        if external is None and internal is not None:
            discrepancies.append(
                ReconciliationDiscrepancy(
                    provider=provider,
                    provider_ref=ref,
                    kind=DiscrepancyKind.missing_provider,
                    internal_amount=internal.amount,
                    detail="Present internally but missing in provider settlement",
                )
            )
            continue
        assert internal is not None and external is not None  # noqa: S101
        if internal.currency.upper() != external.currency.upper():
            discrepancies.append(
                ReconciliationDiscrepancy(
                    provider=provider,
                    provider_ref=ref,
                    kind=DiscrepancyKind.currency_mismatch,
                    internal_amount=internal.amount,
                    provider_amount=external.amount,
                    detail=f"{internal.currency} != {external.currency}",
                )
            )
        elif internal.amount != external.amount:
            discrepancies.append(
                ReconciliationDiscrepancy(
                    provider=provider,
                    provider_ref=ref,
                    kind=DiscrepancyKind.amount_mismatch,
                    internal_amount=internal.amount,
                    provider_amount=external.amount,
                    detail="Amount mismatch",
                )
            )
        elif internal.status.lower() != external.status.lower():
            discrepancies.append(
                ReconciliationDiscrepancy(
                    provider=provider,
                    provider_ref=ref,
                    kind=DiscrepancyKind.status_mismatch,
                    internal_amount=internal.amount,
                    provider_amount=external.amount,
                    detail=f"{internal.status} != {external.status}",
                )
            )
        else:
            matched += 1

    return ReconciliationReport(
        matched_count=matched,
        discrepancies=tuple(discrepancies),
    )


__all__ = [
    "DiscrepancyKind",
    "InternalPaymentRecord",
    "ProviderSettlementRecord",
    "ReconciliationDiscrepancy",
    "ReconciliationReport",
    "reconcile_payments",
]
