"""PII and secret scrubbing utilities for learning traces and artifacts.

Callers: trace_abstractor, reflection_store, playbook_builder, learning_worker.
Constraints: Deterministic regex scrubbing; <= 300 LOC.
"""

from __future__ import annotations

import re
from typing import Any, Final

_EMAIL_RE: Final[re.Pattern[str]] = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
_URL_RE: Final[re.Pattern[str]] = re.compile(r"https?://[^\s<>'\"`]+", re.I)
_TOKEN_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:"
    r"Bearer\s+[A-Za-z0-9._~+/=-]{8,}"
    r"|sk-[A-Za-z0-9]{12,}"
    r"|ghp_[A-Za-z0-9]{12,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|(?:api_key|token|secret|password)\s*[:=]\s*['\"]?[A-Za-z0-9._-]{8,}['\"]?"
    r")",
    re.I,
)
_THAI_ID_DASHED_RE: Final[re.Pattern[str]] = re.compile(r"\b\d-\d{4}-\d{5}-\d{2}-\d\b")
_THAI_ID_PLAIN_RE: Final[re.Pattern[str]] = re.compile(r"(?<!\d)\d{13}(?!\d)")
_PHONE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?<!\d)(?:\+\d{1,3}[\s-]?\d{1,3}|\(?0\d{1,2}\)?)"
    r"[\s-]?\d{3,4}[\s-]?\d{3,4}(?!\d)"
)
_ACCOUNT_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:(?:acct|account|bank|เลขบัญชี)\s*[:#-]?\s*\d{6,16}"
    r"|(?<!\d)\d{3}-\d{1}-\d{5}-\d(?!\d)"
    r"|(?<!\d)\d{10,12}(?!\d))",
    re.I,
)

_SCRUB_RULES: Final[tuple[tuple[re.Pattern[str], str], ...]] = (
    (_EMAIL_RE, "[REDACTED_EMAIL]"),
    (_URL_RE, "[REDACTED_URL]"),
    (_TOKEN_RE, "[REDACTED_TOKEN]"),
    (_THAI_ID_DASHED_RE, "[REDACTED_THAI_ID]"),
    (_THAI_ID_PLAIN_RE, "[REDACTED_THAI_ID]"),
    (_PHONE_RE, "[REDACTED_PHONE]"),
    (_ACCOUNT_RE, "[REDACTED_ACCOUNT]"),
)


def scrub_text(text: str) -> str:
    """Strip emails, links, tokens, Thai IDs, phones, and account numbers."""
    result = text
    for pattern, replacement in _SCRUB_RULES:
        result = pattern.sub(replacement, result)
    return result


def contains_pii(text: str) -> bool:
    """Return True if any PII or secret pattern is detected in `text`."""
    return any(pattern.search(text) is not None for pattern, _ in _SCRUB_RULES)


def scrub_value(value: Any) -> Any:
    """Recursively scrub strings inside dicts, lists, and tuples."""
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, list):
        return [scrub_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(scrub_value(item) for item in value)
    if isinstance(value, dict):
        return {str(k): scrub_value(v) for k, v in value.items()}
    return value


def scrub_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Return a deep-scrubbed copy of `data`."""
    return {str(k): scrub_value(v) for k, v in data.items()}


__all__ = ["contains_pii", "scrub_dict", "scrub_text", "scrub_value"]
