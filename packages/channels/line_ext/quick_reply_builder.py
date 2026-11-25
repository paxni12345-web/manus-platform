"""LINE Quick Reply builder with single-use user-bound approval tokens."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass
from typing import Any, Final

MAX_QUICK_REPLY_ITEMS: Final[int] = 13


@dataclass(frozen=True, slots=True)
class ApprovalTokenRecord:
    """Single-use approval token bound to a LINE user and approval ID."""

    token: str
    user_id: str
    approval_id: str
    expires_at: float


class ApprovalTokenStore:
    """In-memory single-use, user-bound approval token issuer and verifier."""

    def __init__(self, *, ttl_seconds: int = 900) -> None:
        self._ttl_seconds = max(30, ttl_seconds)
        self._tokens: dict[str, ApprovalTokenRecord] = {}

    def issue(self, user_id: str, approval_id: str) -> str:
        """Issue a cryptographically random single-use token bound to user_id."""
        token = secrets.token_urlsafe(16)
        self._tokens[token] = ApprovalTokenRecord(
            token=token,
            user_id=user_id,
            approval_id=approval_id,
            expires_at=time.monotonic() + self._ttl_seconds,
        )
        return token

    def consume(self, token: str, *, user_id: str) -> ApprovalTokenRecord | None:
        """Consume a token once if valid, unexpired, and bound to `user_id`."""
        record = self._tokens.get(token)
        if record is None:
            return None
        if record.user_id != user_id:
            return None
        if time.monotonic() > record.expires_at:
            self._tokens.pop(token, None)
            return None
        self._tokens.pop(token, None)
        return record


def build_approval_quick_reply(
    user_id: str,
    approval_id: str,
    store: ApprovalTokenStore,
) -> dict[str, Any]:
    """Build a LINE quickReply object with single-use approve/reject postbacks."""
    approve_tok = store.issue(user_id, approval_id)
    reject_tok = store.issue(user_id, approval_id)
    items: list[dict[str, Any]] = [
        {
            "type": "action",
            "action": {
                "type": "postback",
                "label": "อนุมัติ",
                "data": f"approve:{approval_id}:{approve_tok}",
                "displayText": "อนุมัติคำขอ",
            },
        },
        {
            "type": "action",
            "action": {
                "type": "postback",
                "label": "ปฏิเสธ",
                "data": f"reject:{approval_id}:{reject_tok}",
                "displayText": "ปฏิเสธคำขอ",
            },
        },
    ]
    return {"items": items[:MAX_QUICK_REPLY_ITEMS]}


__all__ = [
    "ApprovalTokenRecord",
    "ApprovalTokenStore",
    "MAX_QUICK_REPLY_ITEMS",
    "build_approval_quick_reply",
]
