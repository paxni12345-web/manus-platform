"""Creator tax-form status store (provider tokens/refs only, never raw tax IDs)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from packages.contracts.common import utc_now

_RAW_ID_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # US SSN
    re.compile(r"\b\d{2}-\d{7}\b"),  # US EIN
    re.compile(r"\b\d{13}\b"),  # Thai 13-digit National ID / TIN
    re.compile(r"\b\d{9}\b"),  # Raw 9-digit TIN/SSN
)


class TaxFormStatus(StrEnum):
    """Verification status returned by the external tax-compliance provider."""

    not_submitted = "not_submitted"
    pending_verification = "pending_verification"
    verified = "verified"
    rejected = "rejected"


class RawTaxIdRejectedError(ValueError):
    """Raised if caller attempts to store a raw SSN, TIN, or Thai National ID."""


@dataclass(frozen=True)
class TaxFormRecord:
    """Provider-backed tax form reference without any raw tax ID or KYC document."""

    creator_id: str
    provider: str
    provider_form_ref: str
    form_type: str
    status: TaxFormStatus
    updated_at: datetime = field(default_factory=utc_now)


def _assert_no_raw_tax_id(value: str) -> None:
    for pattern in _RAW_ID_PATTERNS:
        if pattern.search(value):
            raise RawTaxIdRejectedError(
                "Raw SSN, TIN, or Thai National ID must never be stored."
            )


@dataclass
class TaxFormService:
    """Stores only external provider form references and verification statuses."""

    _records: dict[str, TaxFormRecord] = field(default_factory=dict)

    def upsert_status(
        self,
        *,
        creator_id: str,
        provider: str,
        provider_form_ref: str,
        form_type: str,
        status: TaxFormStatus,
    ) -> TaxFormRecord:
        """Record a creator's tax-form status using a provider token/ref."""
        _assert_no_raw_tax_id(provider_form_ref)
        _assert_no_raw_tax_id(form_type)
        if not provider_form_ref.strip():
            raise ValueError("provider_form_ref is required")

        rec = TaxFormRecord(
            creator_id=creator_id,
            provider=provider,
            provider_form_ref=provider_form_ref,
            form_type=form_type,
            status=status,
        )
        self._records[creator_id] = rec
        return rec

    def get_status(self, creator_id: str) -> TaxFormRecord | None:
        """Fetch a creator's tax-form verification record."""
        return self._records.get(creator_id)

    def is_verified(self, creator_id: str) -> bool:
        """Return True only when the creator's tax form is verified by the provider."""
        rec = self._records.get(creator_id)
        return rec is not None and rec.status == TaxFormStatus.verified
