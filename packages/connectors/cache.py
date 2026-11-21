"""Short-TTL per-account read cache with write invalidation.

Callers: ConnectorService and connector tool execution wrappers.
Constraints: Read-only results cached for 30-120s; any write invalidates account.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class _CacheEntry:
    value: str
    expires_at: float


class ConnectorReadCache:
    """In-memory TTL cache scoped by (account_id, tool_name, args_digest)."""

    def __init__(self, *, ttl_seconds: float = 60.0) -> None:
        self._ttl_seconds = max(1.0, min(120.0, ttl_seconds))
        self._entries: dict[tuple[str, str, str], _CacheEntry] = {}

    @staticmethod
    def _digest_args(args: dict[str, Any]) -> str:
        raw = json.dumps(args, sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def get(self, account_id: str, tool_name: str, args: dict[str, Any]) -> str | None:
        """Return cached output if present and unexpired."""
        key = (account_id, tool_name, self._digest_args(args))
        entry = self._entries.get(key)
        if entry is None:
            return None
        if time.monotonic() >= entry.expires_at:
            self._entries.pop(key, None)
            return None
        return entry.value

    def set(
        self, account_id: str, tool_name: str, args: dict[str, Any], value: str
    ) -> None:
        """Store a read-only tool result with configured TTL."""
        key = (account_id, tool_name, self._digest_args(args))
        self._entries[key] = _CacheEntry(
            value=value, expires_at=time.monotonic() + self._ttl_seconds
        )

    def invalidate_account(self, account_id: str) -> int:
        """Evict all cached read entries for account_id after a write tool runs."""
        keys = [k for k in self._entries if k[0] == account_id]
        for k in keys:
            self._entries.pop(k, None)
        return len(keys)


__all__ = ["ConnectorReadCache"]
