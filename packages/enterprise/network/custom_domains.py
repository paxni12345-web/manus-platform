"""Custom domain registration, DNS ownership verification, and TLS issuance."""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)


class DomainVerificationError(PermissionError):
    """Raised when ownership verification fails or cert issuance is attempted early."""


class DomainStatus(StrEnum):
    """Lifecycle states for a customer custom domain."""

    pending_verification = "pending_verification"
    verified = "verified"
    cert_issued = "cert_issued"
    revoked = "revoked"


class OwnershipChallenge(BaseModel):
    """DNS TXT challenge proving customer control of a domain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    domain: str
    txt_record_name: str
    txt_record_value: str
    created_at: datetime
    verified_at: datetime | None = None


class TlsCertificate(BaseModel):
    """Issued TLS certificate metadata for a verified custom domain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    cert_id: str
    org_id: str
    domain: str
    issuer: str
    issued_at: datetime
    expires_at: datetime
    fingerprint_sha256: str


class CustomDomainRecord(BaseModel):
    """Full state of a registered custom domain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    domain: str
    status: DomainStatus
    challenge: OwnershipChallenge
    certificate: TlsCertificate | None = None


class CustomDomainManager:
    """Manages custom domain onboarding, DNS verification, and TLS cert issuance."""

    def __init__(self, issuer: str = "Manus Enterprise CA") -> None:
        self._issuer = issuer
        self._domains: dict[tuple[str, str], CustomDomainRecord] = {}

    def register_domain(
        self,
        org_id: str,
        domain: str,
        *,
        now: datetime | None = None,
    ) -> CustomDomainRecord:
        """Register a custom domain and generate a DNS TXT ownership challenge."""
        normalized = domain.lower().strip().rstrip(".")
        if not _DOMAIN_RE.match(normalized):
            raise ValueError(f"Invalid domain name: {domain!r}")
        ts = now or datetime.now(UTC)
        token = f"manus-domain-verify={secrets.token_hex(16)}"
        challenge = OwnershipChallenge(
            org_id=org_id,
            domain=normalized,
            txt_record_name=f"_manus-verify.{normalized}",
            txt_record_value=token,
            created_at=ts,
        )
        record = CustomDomainRecord(
            org_id=org_id,
            domain=normalized,
            status=DomainStatus.pending_verification,
            challenge=challenge,
        )
        self._domains[(org_id, normalized)] = record
        return record

    def get_domain(self, org_id: str, domain: str) -> CustomDomainRecord | None:
        """Retrieve a registered custom domain record."""
        return self._domains.get((org_id, domain.lower().strip().rstrip(".")))

    def verify_ownership(
        self,
        org_id: str,
        domain: str,
        observed_txt_records: list[str],
        *,
        now: datetime | None = None,
    ) -> CustomDomainRecord:
        """Verify domain ownership against observed DNS TXT record values."""
        key = (org_id, domain.lower().strip().rstrip("."))
        record = self._domains.get(key)
        if record is None:
            raise DomainVerificationError(f"Domain {domain!r} is not registered")
        if record.status == DomainStatus.revoked:
            raise DomainVerificationError(f"Domain {domain!r} is revoked")
        if record.challenge.txt_record_value not in observed_txt_records:
            raise DomainVerificationError(
                f"Expected TXT token not found for {record.domain}"
            )
        ts = now or datetime.now(UTC)
        updated = record.model_copy(
            update={
                "status": DomainStatus.verified,
                "challenge": record.challenge.model_copy(update={"verified_at": ts}),
            }
        )
        self._domains[key] = updated
        return updated

    def issue_certificate(
        self,
        org_id: str,
        domain: str,
        *,
        validity_days: int = 90,
        now: datetime | None = None,
    ) -> TlsCertificate:
        """Issue a TLS certificate only after domain ownership is verified."""
        key = (org_id, domain.lower().strip().rstrip("."))
        record = self._domains.get(key)
        if record is None:
            raise DomainVerificationError(f"Domain {domain!r} is not registered")
        if record.status not in (DomainStatus.verified, DomainStatus.cert_issued):
            raise DomainVerificationError(
                f"Cannot issue certificate for {record.domain}: "
                f"status is {record.status}"
            )
        ts = now or datetime.now(UTC)
        cert_id = f"cert_{secrets.token_hex(8)}"
        fingerprint = hashlib.sha256(
            f"{org_id}:{record.domain}:{cert_id}:{ts.isoformat()}".encode()
        ).hexdigest()
        cert = TlsCertificate(
            cert_id=cert_id,
            org_id=org_id,
            domain=record.domain,
            issuer=self._issuer,
            issued_at=ts,
            expires_at=ts + timedelta(days=validity_days),
            fingerprint_sha256=fingerprint,
        )
        self._domains[key] = record.model_copy(
            update={"status": DomainStatus.cert_issued, "certificate": cert}
        )
        return cert
