"""Custom domain ownership verification (DNS TXT) and TLS certificate issuance."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from packages.contracts.common import utc_now


class DomainNotVerifiedError(PermissionError):
    """Raised when attempting to activate or issue a cert for an unverified domain."""


class DnsTxtResolver(Protocol):
    """Port for querying DNS TXT records for a domain."""

    def get_txt_records(self, domain: str) -> list[str]:
        """Return TXT record strings for the given domain."""


@dataclass
class InMemoryDnsResolver:
    """Deterministic in-memory DNS TXT resolver for unit tests."""

    records: dict[str, list[str]] = field(default_factory=dict)

    def get_txt_records(self, domain: str) -> list[str]:
        return list(self.records.get(domain, []))


@dataclass(frozen=True)
class DomainRecord:
    """Domain verification state and issued certificate reference."""

    partner_id: str
    domain: str
    challenge_token: str
    verified: bool = False
    certificate_id: str | None = None
    verified_at: datetime | None = None


@dataclass
class DomainVerificationService:
    """Verifies partner custom domains via DNS TXT before enabling them."""

    resolver: DnsTxtResolver
    _domains: dict[str, DomainRecord] = field(default_factory=dict)

    def request_verification(self, *, partner_id: str, domain: str) -> DomainRecord:
        """Create a DNS TXT challenge token for a custom domain."""
        normalized = domain.strip().lower()
        if not normalized or "." not in normalized:
            raise ValueError(f"Invalid domain: {domain!r}")
        token = f"manus-verify={secrets.token_hex(12)}"
        rec = DomainRecord(
            partner_id=partner_id, domain=normalized, challenge_token=token
        )
        self._domains[normalized] = rec
        return rec

    def verify_and_issue_cert(self, domain: str) -> DomainRecord:
        """Check DNS TXT records and issue a certificate only if verified."""
        normalized = domain.strip().lower()
        rec = self._domains.get(normalized)
        if rec is None:
            raise KeyError(f"No verification request for domain: {normalized}")

        txt_records = self.resolver.get_txt_records(f"_manus-challenge.{normalized}")
        if rec.challenge_token not in txt_records:
            raise DomainNotVerifiedError(
                f"DNS TXT record missing expected token for {normalized}"
            )

        verified_rec = DomainRecord(
            partner_id=rec.partner_id,
            domain=rec.domain,
            challenge_token=rec.challenge_token,
            verified=True,
            certificate_id=f"cert_{secrets.token_hex(8)}",
            verified_at=utc_now(),
        )
        self._domains[normalized] = verified_rec
        return verified_rec

    def is_domain_enabled(self, domain: str) -> bool:
        """Return True only when the domain is verified and has a certificate."""
        rec = self._domains.get(domain.strip().lower())
        return rec is not None and rec.verified and rec.certificate_id is not None
