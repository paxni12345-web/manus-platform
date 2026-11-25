"""DNS TXT domain verification for organization SSO.

Callers: apps/api/routers/sso.py, packages/orgs/sso/enforcement.py, unit tests.
Constraints: Unverified domains cannot be used for SSO login.
"""

from __future__ import annotations

import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from packages.contracts.errors import AppError, ErrorCode


@dataclass(slots=True)
class DomainVerificationRecord:
    """DNS TXT verification challenge and verification state for an org domain."""

    org_id: str
    domain: str
    txt_record_name: str
    txt_value: str
    verified_at: datetime | None = None

    @property
    def is_verified(self) -> bool:
        """Return True when the domain has been verified."""
        return self.verified_at is not None


class DomainVerificationService:
    """Manages DNS TXT domain ownership challenges for SSO."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], DomainVerificationRecord] = {}

    @staticmethod
    def _normalize_domain(domain: str) -> str:
        normalized = domain.strip().lower().rstrip(".")
        if not normalized or "." not in normalized or " " in normalized:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid domain '{domain}'.")
        return normalized

    def create_challenge(
        self,
        org_id: str,
        domain: str,
        *,
        token: str | None = None,
    ) -> DomainVerificationRecord:
        """Create or refresh a DNS TXT verification challenge for `(org_id, domain)`."""
        norm = self._normalize_domain(domain)
        challenge_token = token or secrets.token_urlsafe(24)
        rec = DomainVerificationRecord(
            org_id=org_id,
            domain=norm,
            txt_record_name=f"_manus-verify.{norm}",
            txt_value=f"manus-sso-verify={challenge_token}",
        )
        self._records[(org_id, norm)] = rec
        return rec

    def verify_domain(
        self,
        org_id: str,
        domain: str,
        txt_records: Sequence[str],
        *,
        now: datetime | None = None,
    ) -> DomainVerificationRecord:
        """Verify domain ownership against observed DNS TXT record values."""
        norm = self._normalize_domain(domain)
        rec = self._records.get((org_id, norm))
        if rec is None:
            raise AppError(
                ErrorCode.ORG_INVITATION_INVALID,
                f"No verification challenge found for domain '{norm}'.",
            )
        normalized_txt = {val.strip().strip('"') for val in txt_records}
        if rec.txt_value not in normalized_txt:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                f"DNS TXT record '{rec.txt_record_name}' missing expected token.",
            )
        rec.verified_at = now or datetime.now(tz=UTC)
        return rec

    def is_domain_verified(self, org_id: str, domain: str) -> bool:
        """Return True if `(org_id, domain)` has completed DNS TXT verification."""
        norm = self._normalize_domain(domain)
        rec = self._records.get((org_id, norm))
        return rec is not None and rec.is_verified

    def require_verified_domain(self, org_id: str, domain: str) -> None:
        """Raise ORG_PERMISSION_DENIED if the domain is not verified for SSO."""
        if not self.is_domain_verified(org_id, domain):
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                f"Domain '{domain}' is not verified for SSO.",
            )


__all__ = ["DomainVerificationRecord", "DomainVerificationService"]
