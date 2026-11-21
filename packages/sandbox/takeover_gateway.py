"""Signed short-TTL WebSocket URL issuer and verifier for browser takeover.

Callers: API takeover router, SandboxManager, and unit tests.
Constraints: Enforces owner user_id check and short expiry TTL; <120 LOC.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlencode


class TakeoverGatewayError(PermissionError):
    """Raised when a takeover WS URL is expired, tampered, or owned by another user."""


@dataclass
class TakeoverGateway:
    """Issues and verifies HMAC-signed short-TTL takeover WebSocket URLs."""

    signing_secret: str = "manus-takeover-gateway-dev-secret"  # noqa: S105
    default_ttl_s: int = 120
    _clock: Callable[[], float] = field(default=time.time)

    def issue_ws_url(
        self,
        *,
        base_ws_url: str,
        task_id: str,
        owner_user_id: str,
        ttl_s: int | None = None,
    ) -> str:
        """Mint a signed short-TTL WS URL bound to `task_id` and `owner_user_id`."""
        ttl = max(10, min(900, ttl_s if ttl_s is not None else self.default_ttl_s))
        exp = int(self._clock()) + ttl
        sig = self._sign(task_id=task_id, user_id=owner_user_id, exp=exp)
        qs = urlencode(
            {"task_id": task_id, "user_id": owner_user_id, "exp": exp, "sig": sig}
        )
        sep = "&" if "?" in base_ws_url else "?"
        return f"{base_ws_url}{sep}{qs}"

    def verify_access(
        self,
        *,
        task_id: str,
        token_user_id: str,
        requesting_user_id: str,
        exp: int,
        sig: str,
    ) -> None:
        """Verify signature, owner identity, and non-expiration."""
        if token_user_id != requesting_user_id:
            raise TakeoverGatewayError("User does not own this takeover session")
        if int(self._clock()) > exp:
            raise TakeoverGatewayError("Takeover WebSocket URL expired")
        expected = self._sign(task_id=task_id, user_id=token_user_id, exp=exp)
        if not hmac.compare_digest(expected, sig):
            raise TakeoverGatewayError("Invalid takeover WebSocket signature")

    def _sign(self, *, task_id: str, user_id: str, exp: int) -> str:
        msg = f"{task_id}:{user_id}:{exp}".encode()
        return hmac.new(
            self.signing_secret.encode("utf-8"), msg, hashlib.sha256
        ).hexdigest()
