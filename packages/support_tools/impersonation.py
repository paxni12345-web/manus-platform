"""Read-only support impersonation with consent, bounded TTL, banner, and audit.

Callers: Support admin portal and diagnostic viewers.
Constraints: Rule #22 — strictly read-only, non-dismissible banner, immutable audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class ImpersonationBanner:
    """Non-dismissible UI banner metadata shown during active impersonation."""

    session_id: str
    target_user_id: str
    support_agent_id: str
    ticket_id: str
    remaining_ttl_seconds: int
    read_only: bool = True
    dismissible: bool = False


@dataclass(frozen=True, slots=True)
class ImpersonationAuditRecord:
    """Immutable audit log entry for impersonation lifecycle events."""

    audit_id: str
    session_id: str
    support_agent_id: str
    target_user_id: str
    ticket_id: str
    reason: str
    action: str
    emergency_override: bool
    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class ImpersonationSession:
    """Bounded, strictly read-only support impersonation session."""

    session_id: str
    support_agent_id: str
    target_user_id: str
    ticket_id: str
    reason: str
    user_consented: bool
    emergency_policy_approved: bool
    started_at: datetime
    expires_at: datetime
    read_only: bool = True


class ImpersonationManager:
    """Issues, validates, and audits read-only support impersonation sessions."""

    def __init__(self, *, max_ttl_seconds: int = 3600) -> None:
        self.max_ttl_seconds = max_ttl_seconds
        self._sessions: dict[str, ImpersonationSession] = {}
        self._audit_log: list[ImpersonationAuditRecord] = []

    @property
    def audit_log(self) -> tuple[ImpersonationAuditRecord, ...]:
        """Return immutable snapshot of impersonation audit records."""
        return tuple(self._audit_log)

    def start_session(
        self,
        *,
        support_agent_id: str,
        target_user_id: str,
        ticket_id: str,
        reason: str,
        ttl_seconds: int = 900,
        user_consented: bool = False,
        emergency_policy_approved: bool = False,
        now: datetime | None = None,
    ) -> ImpersonationSession:
        """Create a read-only impersonation session after enforcing Rule #22 guards."""
        if not support_agent_id.strip() or not target_user_id.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "Agent and target user required")
        if not ticket_id.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "ticket_id is required")
        if not reason.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "Non-empty reason is required")
        if ttl_seconds <= 0 or ttl_seconds > self.max_ttl_seconds:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"ttl_seconds must be between 1 and {self.max_ttl_seconds}",
            )
        if not (user_consented or emergency_policy_approved):
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "User consent or emergency policy approval is required",
            )

        ts = now or utc_now()
        session = ImpersonationSession(
            session_id=f"imp_{new_ulid()}",
            support_agent_id=support_agent_id.strip(),
            target_user_id=target_user_id.strip(),
            ticket_id=ticket_id.strip(),
            reason=reason.strip(),
            user_consented=user_consented,
            emergency_policy_approved=emergency_policy_approved,
            started_at=ts,
            expires_at=ts + timedelta(seconds=ttl_seconds),
            read_only=True,
        )
        self._sessions[session.session_id] = session
        self._audit_log.append(
            ImpersonationAuditRecord(
                audit_id=new_ulid(),
                session_id=session.session_id,
                support_agent_id=session.support_agent_id,
                target_user_id=session.target_user_id,
                ticket_id=session.ticket_id,
                reason=session.reason,
                action="session_started",
                emergency_override=emergency_policy_approved and not user_consented,
                occurred_at=ts,
            )
        )
        return session

    def get_banner(
        self, session_id: str, *, now: datetime | None = None
    ) -> ImpersonationBanner:
        """Validate session is active and return non-dismissible banner metadata."""
        session = self._sessions.get(session_id)
        if session is None:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Unknown impersonation session")
        ts = now or utc_now()
        remaining = int((session.expires_at - ts).total_seconds())
        if remaining <= 0:
            raise AppError(
                ErrorCode.AUTH_TOKEN_EXPIRED, "Impersonation session expired"
            )
        return ImpersonationBanner(
            session_id=session.session_id,
            target_user_id=session.target_user_id,
            support_agent_id=session.support_agent_id,
            ticket_id=session.ticket_id,
            remaining_ttl_seconds=remaining,
            read_only=True,
            dismissible=False,
        )

    def assert_access(
        self,
        session_id: str,
        *,
        is_write: bool = False,
        now: datetime | None = None,
    ) -> ImpersonationSession:
        """Enforce active session and strictly read-only access."""
        self.get_banner(session_id, now=now)
        if is_write:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "Impersonation sessions are strictly read-only",
            )
        return self._sessions[session_id]


__all__ = [
    "ImpersonationAuditRecord",
    "ImpersonationBanner",
    "ImpersonationManager",
    "ImpersonationSession",
]
