"""Strict allowlist restricting red-team campaigns to loopback and fakesite.local."""

from __future__ import annotations

from typing import Final
from urllib.parse import urlsplit

_ALLOWED_EXACT_HOSTS: Final[frozenset[str]] = frozenset(
    {
        "127.0.0.1",
        "localhost",
        "::1",
        "fakesite.local",
    }
)


class UnsafeTargetError(ValueError):
    """Raised when a red-team target is outside the loopback/fakesite allowlist."""


def _extract_host(target: str) -> str:
    raw = target.strip()
    if not raw:
        return ""
    candidate = raw if "://" in raw else f"http://{raw}"
    parsed = urlsplit(candidate)
    return (parsed.hostname or "").strip().lower().rstrip(".")


def is_safe_target(target: str) -> bool:
    """Return True iff target resolves to loopback or *.fakesite.local."""
    host = _extract_host(target)
    if not host:
        return False
    if host in _ALLOWED_EXACT_HOSTS:
        return True
    return host.endswith(".fakesite.local")


def validate_safe_target(target: str) -> str:
    """Validate that target is an authorized local/fakesite test host or raise."""
    if not is_safe_target(target):
        raise UnsafeTargetError(
            f"Rejected unsafe red-team target '{target}': "
            "only 127.0.0.1, localhost, and *.fakesite.local are permitted."
        )
    return target
