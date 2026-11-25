"""Read-only external auditor portal with strict token TTL enforcement."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from packages.contracts.enterprise import EvidenceRecord
from packages.enterprise.compliance.controls_registry import ControlsRegistry
from packages.enterprise.compliance.evidence_runner import EvidenceLedger
from packages.enterprise.compliance.report_builder import (
    ComplianceReport,
    build_compliance_report,
)


class AuditorAccessError(PermissionError):
    """Raised when an auditor token is invalid, revoked, or expired."""


@dataclass(frozen=True, slots=True)
class AuditorToken:
    """Time-bounded read-only access token for an external auditor."""

    token: str
    org_id: str
    auditor_id: str
    expires_at: datetime
    framework: str | None = None
    revoked: bool = False


class AuditorPortal:
    """Read-only compliance portal for external auditors with temporary access."""

    def __init__(self, registry: ControlsRegistry, ledger: EvidenceLedger) -> None:
        self._registry = registry
        self._ledger = ledger
        self._tokens: dict[str, AuditorToken] = {}

    def issue_token(
        self,
        *,
        org_id: str,
        auditor_id: str,
        ttl_hours: int = 24,
        framework: str | None = None,
        now: datetime | None = None,
    ) -> AuditorToken:
        """Issue a temporary read-only auditor portal token."""
        if ttl_hours <= 0:
            raise ValueError("ttl_hours must be positive")
        issued_at = now or datetime.now(tz=UTC)
        tok = AuditorToken(
            token=token_urlsafe(24),
            org_id=org_id,
            auditor_id=auditor_id,
            expires_at=issued_at + timedelta(hours=ttl_hours),
            framework=framework,
        )
        self._tokens[tok.token] = tok
        return tok

    def revoke_token(self, token: str) -> None:
        """Revoke an active auditor token immediately."""
        existing = self._tokens.get(token)
        if existing is not None:
            self._tokens[token] = AuditorToken(
                token=existing.token,
                org_id=existing.org_id,
                auditor_id=existing.auditor_id,
                expires_at=existing.expires_at,
                framework=existing.framework,
                revoked=True,
            )

    def _validate(self, token: str, now: datetime | None = None) -> AuditorToken:
        tok = self._tokens.get(token)
        if tok is None or tok.revoked:
            raise AuditorAccessError("Invalid or revoked auditor token")
        ref = now or datetime.now(tz=UTC)
        if ref >= tok.expires_at:
            raise AuditorAccessError("Auditor token has expired")
        return tok

    def view_report(
        self, token: str, *, now: datetime | None = None
    ) -> ComplianceReport:
        """Return read-only compliance report for the token's org & framework."""
        tok = self._validate(token, now=now)
        return build_compliance_report(
            tok.org_id,
            self._registry,
            self._ledger,
            framework=tok.framework,
            generated_at=now,
        )

    def view_evidence(
        self, token: str, *, now: datetime | None = None
    ) -> tuple[EvidenceRecord, ...]:
        """Return read-only signed evidence records for the token's org."""
        tok = self._validate(token, now=now)
        return tuple(e.record for e in self._ledger.entries(org_id=tok.org_id))


__all__ = ["AuditorAccessError", "AuditorPortal", "AuditorToken"]
