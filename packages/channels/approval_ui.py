"""Interactive approval prompt builder and user-bound one-time token verifier.

Callers: Gateway and channel_worker when a tool requires human approval.
Constraints: Approval tokens are bound to (user_id, approval_id) and expire.
"""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field

from packages.channels.messages import OutboundBlock, OutboundMessage, PostbackAction
from packages.contracts.channels import ChannelKind
from packages.contracts.errors import AppError, ErrorCode


@dataclass(slots=True)
class ApprovalChallenge:
    """One-time approval challenge bound to a specific user and expiry."""

    token: str
    approval_id: str
    user_id: str
    expires_at: float
    consumed: bool = False


@dataclass(slots=True)
class ChannelApprovalManager:
    """Issues and verifies channel-agnostic interactive approval prompts."""

    ttl_seconds: int = 300
    _challenges: dict[str, ApprovalChallenge] = field(default_factory=dict)

    def create_prompt(
        self,
        *,
        channel: ChannelKind,
        thread: str,
        approval_id: str,
        user_id: str,
        summary: str,
        now_ts: float | None = None,
    ) -> tuple[OutboundMessage, str]:
        """Create OutboundMessage with Approve/Reject buttons and bound token."""
        now = time.monotonic() if now_ts is None else now_ts
        token = secrets.token_urlsafe(16)
        self._challenges[token] = ApprovalChallenge(
            token=token,
            approval_id=approval_id,
            user_id=user_id,
            expires_at=now + self.ttl_seconds,
        )
        msg = OutboundMessage(
            channel=channel,
            thread=thread,
            blocks=[OutboundBlock(kind="notice", text=summary)],
            actions=[
                PostbackAction(
                    action_id="approve",
                    label="Approve",
                    value=f"approve:{token}",
                ),
                PostbackAction(
                    action_id="reject",
                    label="Reject",
                    value=f"reject:{token}",
                ),
            ],
        )
        return msg, token

    def resolve_decision(
        self,
        *,
        token: str,
        acting_user_id: str,
        decision: str,
        now_ts: float | None = None,
    ) -> tuple[str, bool]:
        """Verify user ownership, expiry, and single-use before returning decision."""
        now = time.monotonic() if now_ts is None else now_ts
        challenge = self._challenges.get(token)
        if challenge is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Unknown approval token.")
        if challenge.user_id != acting_user_id:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "Approval token is bound to another user.",
            )
        if challenge.consumed:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                "Approval token has already been used.",
            )
        if now > challenge.expires_at:
            raise AppError(
                ErrorCode.AUTH_TOKEN_EXPIRED,
                "Approval token has expired.",
            )
        challenge.consumed = True
        return challenge.approval_id, decision.lower() == "approve"


__all__ = ["ApprovalChallenge", "ChannelApprovalManager"]
