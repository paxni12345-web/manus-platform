"""Hard-block prohibited sensitive categories before memory persistence.

Callers: MemoryService, memory_save tool, and unit tests.
Constraints: Blocks cards, SSNs, Thai IDs, API keys/tokens, and private keys.
"""

from __future__ import annotations

import re
from typing import Final

from packages.contracts.errors import AppError, ErrorCode

_PROHIBITED_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "api_key_or_token",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[bp]-[A-Za-z0-9-]{10,})\b"
        ),
    ),
    (
        "private_key",
        re.compile(r"-----BEGIN\s+(?:RSA\s+|EC\s+|OPENSSH\s+)?PRIVATE\s+KEY-----"),
    ),
    (
        "password_assignment",
        re.compile(r"\b(?:password|passwd|secret_key)\s*[:=]\s*\S{4,}", re.IGNORECASE),
    ),
    ("us_ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("credit_card", re.compile(r"\b(?:\d[ -]*?){13,19}\b")),
)


def check_memory_policy(text: str) -> None:
    """Raise AppError(MEMORY_POLICY_FORBIDDEN) if text has prohibited secrets/PII."""
    if not text or not text.strip():
        raise AppError(
            ErrorCode.MEMORY_POLICY_FORBIDDEN,
            "Memory text must not be empty",
        )
    for category, pattern in _PROHIBITED_PATTERNS:
        if pattern.search(text):
            raise AppError(
                ErrorCode.MEMORY_POLICY_FORBIDDEN,
                f"Prohibited sensitive content detected ({category})",
                details={"category": category},
            )


__all__ = ["check_memory_policy"]
