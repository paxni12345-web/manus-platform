"""Per-category input, output, timeout, and memory limits for ext2 tools.

Callers: ext2 tools, sandbox_runner, output_utils, and unit tests.
Constraints: Imports only packages.contracts and packages.tools; <= 300 LOC.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from packages.contracts.errors import ErrorCode
from packages.tools.errors import ToolArgumentError, ToolExecutionError


@dataclass(frozen=True, slots=True)
class CategoryLimits:
    """Resource and payload bounds for a tool category."""

    max_input_bytes: int
    max_output_bytes: int
    timeout_s: int
    max_memory_mb: int


DEFAULT_CATEGORY_LIMITS: Final[dict[str, CategoryLimits]] = {
    "general": CategoryLimits(64 * 1024, 256 * 1024, 30, 256),
    "analytics": CategoryLimits(512 * 1024, 1024 * 1024, 60, 512),
    "devtools": CategoryLimits(256 * 1024, 512 * 1024, 60, 512),
    "media": CategoryLimits(1024 * 1024, 2 * 1024 * 1024, 120, 1024),
    "web": CategoryLimits(64 * 1024, 512 * 1024, 45, 256),
    "thai": CategoryLimits(128 * 1024, 256 * 1024, 30, 256),
}


class LimitExceededError(ToolExecutionError):
    """Raised when tool input or output exceeds its category limit."""


def get_limits(
    category: str,
    overrides: Mapping[str, CategoryLimits] | None = None,
) -> CategoryLimits:
    """Return CategoryLimits for category, falling back to 'general'."""
    if overrides and category in overrides:
        return overrides[category]
    return DEFAULT_CATEGORY_LIMITS.get(category, DEFAULT_CATEGORY_LIMITS["general"])


def _byte_size(payload: str | bytes) -> int:
    return len(payload) if isinstance(payload, bytes) else len(payload.encode("utf-8"))


def enforce_input_limit(
    payload: str | bytes,
    category: str = "general",
    *,
    overrides: Mapping[str, CategoryLimits] | None = None,
) -> int:
    """Validate input payload byte size against category limits."""
    limits = get_limits(category, overrides)
    size = _byte_size(payload)
    if size > limits.max_input_bytes:
        raise ToolArgumentError(
            f"Input size {size} bytes exceeds {category!r} limit "
            f"({limits.max_input_bytes} bytes)",
            hint=f"Reduce input size below {limits.max_input_bytes} bytes.",
        )
    return size


def enforce_output_limit(
    payload: str | bytes,
    category: str = "general",
    *,
    overrides: Mapping[str, CategoryLimits] | None = None,
) -> int:
    """Validate output payload byte size against category limits."""
    limits = get_limits(category, overrides)
    size = _byte_size(payload)
    if size > limits.max_output_bytes:
        raise LimitExceededError(
            ErrorCode.VALIDATION_ERROR,
            f"Output size {size} bytes exceeds {category!r} limit "
            f"({limits.max_output_bytes} bytes)",
            hint="Truncate output or write full result to a workspace artifact.",
            retryable=False,
        )
    return size


__all__ = [
    "CategoryLimits",
    "DEFAULT_CATEGORY_LIMITS",
    "LimitExceededError",
    "enforce_input_limit",
    "enforce_output_limit",
    "get_limits",
]
