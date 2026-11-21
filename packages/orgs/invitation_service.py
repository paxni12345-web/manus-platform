"""Organization email invitation lifecycle with hashed tokens and 7-day expiry.

Callers: apps/api/routers/invitations.py and unit tests.
Constraints: Token stored as SHA-256 hash; single-use; email must match; <= 280 LOC.
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from packages.contracts.common import UserId, new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Invitation, Member, Permission, Role
from packages.orgs.rbac import require_permission

INVITE_TTL_DAYS = 7


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class _InviteRecord:
    invitation: Invitation
    used_at: datetime | None = None
    revoked_at: datetime | None = None


class InvitationService:
    """Issues, accepts, revokes, and resends organization invitations."""

    def __init__(self, ttl_days: int = INVITE_TTL_DAYS) -> None:
        self._ttl_days = ttl_days
        self._records: dict[str, _InviteRecord] = {}
        self._by_hash: dict[str, str] = {}

    def create_invitation(
        self,
        org_id: str,
        actor: Member,
        email: str,
        role: Role = Role.member,
        now: datetime | None = None,
    ) -> tuple[Invitation, str]:
        """Create a new invitation and return (Invitation, raw_token)."""
        require_permission(actor, Permission.members_manage)
        if role == Role.owner and actor.role != Role.owner:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED, "Only owners can invite owners"
            )
        issued_at = now or datetime.now(tz=UTC)
        raw_token = secrets.token_urlsafe(32)
        token_hash = _hash_token(raw_token)
        inv = Invitation(
            id=new_ulid(),
            org_id=org_id,
            email=email.strip().lower(),
            role=role,
            expires_at=issued_at + timedelta(days=self._ttl_days),
            token_hash=token_hash,
        )
        self._records[inv.id] = _InviteRecord(invitation=inv)
        self._by_hash[token_hash] = inv.id
        return inv, raw_token

    def accept_invitation(
        self,
        raw_token: str,
        user_id: str,
        user_email: str,
        now: datetime | None = None,
    ) -> Member:
        """Validate token, expiry, single-use, and email match; return new Member."""
        token_hash = _hash_token(raw_token)
        inv_id = self._by_hash.get(token_hash)
        if inv_id is None:
            raise AppError(ErrorCode.ORG_INVITATION_INVALID, "Invalid invitation token")
        rec = self._records[inv_id]
        if rec.revoked_at is not None:
            raise AppError(
                ErrorCode.ORG_INVITATION_INVALID, "Invitation has been revoked"
            )
        if rec.used_at is not None:
            raise AppError(
                ErrorCode.ORG_INVITATION_INVALID, "Invitation already accepted"
            )
        current = now or datetime.now(tz=UTC)
        if current >= rec.invitation.expires_at:
            raise AppError(ErrorCode.ORG_INVITATION_INVALID, "Invitation has expired")
        if str(rec.invitation.email).lower() != user_email.strip().lower():
            raise AppError(
                ErrorCode.ORG_INVITATION_INVALID,
                "Invitation email does not match authenticated user",
            )
        rec.used_at = current
        return Member(
            org_id=rec.invitation.org_id,
            user_id=UserId(user_id),
            role=rec.invitation.role,
            status="active",
        )

    def revoke_invitation(self, invitation_id: str, actor: Member) -> None:
        """Revoke a pending invitation."""
        require_permission(actor, Permission.members_manage)
        rec = self._records.get(invitation_id)
        if rec is None or rec.invitation.org_id != actor.org_id:
            raise AppError(ErrorCode.ORG_INVITATION_INVALID, "Invitation not found")
        rec.revoked_at = datetime.now(tz=UTC)

    def resend_invitation(
        self,
        invitation_id: str,
        actor: Member,
        now: datetime | None = None,
    ) -> tuple[Invitation, str]:
        """Rotate token and extend expiry for a pending invitation."""
        require_permission(actor, Permission.members_manage)
        rec = self._records.get(invitation_id)
        if rec is None or rec.invitation.org_id != actor.org_id:
            raise AppError(ErrorCode.ORG_INVITATION_INVALID, "Invitation not found")
        if rec.used_at is not None or rec.revoked_at is not None:
            raise AppError(
                ErrorCode.ORG_INVITATION_INVALID, "Invitation is no longer active"
            )
        self._by_hash.pop(rec.invitation.token_hash, None)
        raw_token = secrets.token_urlsafe(32)
        new_hash = _hash_token(raw_token)
        issued_at = now or datetime.now(tz=UTC)
        updated = rec.invitation.model_copy(
            update={
                "token_hash": new_hash,
                "expires_at": issued_at + timedelta(days=self._ttl_days),
            }
        )
        rec.invitation = updated
        self._by_hash[new_hash] = updated.id
        return updated, raw_token


__all__ = ["INVITE_TTL_DAYS", "InvitationService"]
