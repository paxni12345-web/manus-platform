"""Privacy and PDPA helpers for external channel identities and logs.

Callers: Gateway, repositories, logging, PDPA deletion handlers.
Constraints: Never log raw external IDs; hash external IDs with SHA-256.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from packages.contracts.channels import ChannelKind


def hash_external_id(channel: ChannelKind, external_id: str, *, salt: str = "") -> str:
    """Return deterministic SHA-256 hex digest for an external user ID."""
    payload = f"{salt}:{channel.value}:{external_id}".encode()
    return hashlib.sha256(payload).hexdigest()


def mask_external_id(external_id: str) -> str:
    """Mask an external ID for safe structured logging."""
    cleaned = external_id.strip()
    if len(cleaned) <= 4:
        return "***"
    return f"{cleaned[:2]}***{cleaned[-2:]}"


@dataclass(slots=True)
class ChannelPrivacyEraser:
    """Coordinates PDPA/GDPR erasure across in-memory or repo-backed channel stores."""

    identities: dict[tuple[ChannelKind, str], str] = field(default_factory=dict)
    sessions: dict[tuple[ChannelKind, str], str] = field(default_factory=dict)
    logs: list[dict[str, str]] = field(default_factory=list)

    def erase_user_data(self, *, user_id: str) -> dict[str, int]:
        """Remove all channel identities, session links, and user log refs."""
        id_keys = [k for k, uid in self.identities.items() if uid == user_id]
        for k in id_keys:
            del self.identities[k]

        sess_keys = [
            k for k, tid in self.sessions.items() if tid.startswith(f"{user_id}:")
        ]
        for k in sess_keys:
            del self.sessions[k]

        before_logs = len(self.logs)
        self.logs[:] = [row for row in self.logs if row.get("user_id") != user_id]
        return {
            "identities_removed": len(id_keys),
            "sessions_removed": len(sess_keys),
            "logs_removed": before_logs - len(self.logs),
        }


__all__ = ["ChannelPrivacyEraser", "hash_external_id", "mask_external_id"]
