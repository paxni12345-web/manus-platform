"""24-hour Idempotency-Key deduplication for mutating POST endpoints.

Callers: FastAPI middleware/routers and unit tests.
Constraints: Supports Redis or in-memory store; 24h TTL; <120 LOC.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.errors import AppError, ErrorCode


@dataclass
class CachedIdempotencyRecord:
    """Stored response for a previously executed Idempotency-Key."""

    request_hash: str
    status_code: int
    body: Any
    expires_at: float


@dataclass
class IdempotencyStore:
    """24-hour Idempotency-Key store detecting replays and payload conflicts."""

    ttl_seconds: int = 86_400
    _clock: Callable[[], float] = field(default=time.monotonic)
    _records: dict[str, CachedIdempotencyRecord] = field(default_factory=dict)

    @staticmethod
    def hash_payload(payload: bytes) -> str:
        """Return SHA-256 hex digest of request body bytes."""
        return hashlib.sha256(payload).hexdigest()

    def lookup(
        self, *, scope_key: str, request_hash: str
    ) -> CachedIdempotencyRecord | None:
        """Return cached response if valid; raise 409 on payload mismatch."""
        rec = self._records.get(scope_key)
        if rec is None:
            return None
        if self._clock() >= rec.expires_at:
            del self._records[scope_key]
            return None
        if rec.request_hash != request_hash:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                "Idempotency-Key reused with different request payload",
            )
        return rec

    def store(
        self, *, scope_key: str, request_hash: str, status_code: int, body: Any
    ) -> CachedIdempotencyRecord:
        """Persist response for `ttl_seconds` (default 24h)."""
        rec = CachedIdempotencyRecord(
            request_hash=request_hash,
            status_code=status_code,
            body=body,
            expires_at=self._clock() + self.ttl_seconds,
        )
        self._records[scope_key] = rec
        return rec
