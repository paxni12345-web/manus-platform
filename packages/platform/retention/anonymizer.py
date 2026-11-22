"""PII anonymizer for retained audit and financial ledger records.

Callers: PdpaService and RetentionPurgeJob.
Constraints: Replaces email, name, ip, phone, and user_id with deterministic hashes.
"""

from __future__ import annotations

import hashlib
from typing import Any, Final

_PII_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "email",
        "name",
        "full_name",
        "phone",
        "ip",
        "ip_address",
        "address",
        "user_agent",
        "oauth_subject",
    }
)


def _pseudonym(value: str, salt: str) -> str:
    digest = hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:16]
    return f"anon_{digest}"


def anonymize_record(
    record: dict[str, Any], *, salt: str = "manus-pdpa"
) -> dict[str, Any]:
    """Return a copy of record with all PII fields stripped or pseudonymized."""
    cleaned: dict[str, Any] = {}
    for key, val in record.items():
        lowered = key.lower()
        if lowered in _PII_FIELDS:
            cleaned[key] = "[ANONYMIZED]"
        elif lowered in {"user_id", "actor_id", "owner_id"} and isinstance(val, str):
            cleaned[key] = _pseudonym(val, salt)
        elif isinstance(val, dict):
            cleaned[key] = anonymize_record(val, salt=salt)
        else:
            cleaned[key] = val
    return cleaned


__all__ = ["anonymize_record"]
