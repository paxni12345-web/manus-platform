"""PII-free product analytics event schema rejecting sensitive fields.

Callers: AnalyticsSink and API/worker telemetry emitters.
Constraints: Rejects email, prompt, message, token, secret, or raw IP fields.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, Field, field_validator

FORBIDDEN_ANALYTICS_KEYS: Final[frozenset[str]] = frozenset(
    {
        "email",
        "prompt",
        "message",
        "content",
        "token",
        "secret",
        "password",
        "ip",
        "ip_address",
        "name",
    }
)


class AnalyticsEvent(BaseModel):
    """PII-free product telemetry event."""

    event_name: str = Field(min_length=1, max_length=120)
    distinct_id: str = Field(min_length=1, max_length=128)
    properties: dict[str, Any] = Field(default_factory=dict)

    @field_validator("properties")
    @classmethod
    def _reject_pii(cls, props: dict[str, Any]) -> dict[str, Any]:
        for key in props:
            if key.lower() in FORBIDDEN_ANALYTICS_KEYS:
                raise ValueError(f"Forbidden PII field in analytics: {key!r}")
        return props


def build_analytics_event(
    event_name: str, *, distinct_id: str, properties: dict[str, Any] | None = None
) -> AnalyticsEvent:
    """Validate and construct a PII-free AnalyticsEvent."""
    return AnalyticsEvent(
        event_name=event_name,
        distinct_id=distinct_id,
        properties=dict(properties or {}),
    )


__all__ = ["AnalyticsEvent", "FORBIDDEN_ANALYTICS_KEYS", "build_analytics_event"]
