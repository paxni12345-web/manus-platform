"""One-time code / magic-link identity linking between external users and accounts.

Callers: Gateway, API channels router, /link command handler.
Constraints: Link codes are single-use and expire after TTL.
"""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field

from packages.contracts.channels import ChannelKind, ExternalIdentity
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode


@dataclass(slots=True)
class PendingLinkCode:
    """Short-lived one-time code issued to an authenticated internal user."""

    code: str
    user_id: str
    channel: ChannelKind
    expires_at: float
    used: bool = False


@dataclass(slots=True)
class IdentityLinker:
    """Manages one-time link codes and external_user -> user_id mappings."""

    ttl_seconds: int = 300
    _codes: dict[str, PendingLinkCode] = field(default_factory=dict)
    _links: dict[tuple[ChannelKind, str], ExternalIdentity] = field(
        default_factory=dict
    )

    def issue_code(
        self,
        *,
        user_id: str,
        channel: ChannelKind,
        now_ts: float | None = None,
    ) -> PendingLinkCode:
        """Issue a new single-use 8-character uppercase link code."""
        now = time.monotonic() if now_ts is None else now_ts
        code = secrets.token_hex(4).upper()
        pending = PendingLinkCode(
            code=code,
            user_id=user_id,
            channel=channel,
            expires_at=now + self.ttl_seconds,
        )
        self._codes[code] = pending
        return pending

    def redeem_code(
        self,
        *,
        code: str,
        channel: ChannelKind,
        external_user: str,
        now_ts: float | None = None,
    ) -> ExternalIdentity:
        """Consume a valid, unexpired code and bind external_user to user_id."""
        now = time.monotonic() if now_ts is None else now_ts
        pending = self._codes.get(code.strip().upper())
        if pending is None or pending.channel is not channel:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid link code.")
        if pending.used:
            raise AppError(ErrorCode.INVALID_TRANSITION, "Link code already used.")
        if now > pending.expires_at:
            raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "Link code expired.")

        pending.used = True
        identity = ExternalIdentity(
            channel=channel,
            external_id=external_user,
            user_id=pending.user_id,
            linked_at=utc_now(),
        )
        self._links[(channel, external_user)] = identity
        return identity

    def resolve_user(self, channel: ChannelKind, external_user: str) -> str | None:
        """Return internal user_id for an external account, or None if unlinked."""
        identity = self._links.get((channel, external_user))
        return identity.user_id if identity is not None else None

    def unlink(self, channel: ChannelKind, external_user: str) -> bool:
        """Remove an existing external identity binding."""
        return self._links.pop((channel, external_user), None) is not None


__all__ = ["IdentityLinker", "PendingLinkCode"]
