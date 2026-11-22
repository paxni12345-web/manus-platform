"""Stable public webhook payload projection stripping internal secrets.

Callers: WebhookDispatcher and webhook_dispatch_worker.
Constraints: Strips internal/secret keys and emits versioned envelope.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, Field

_STRIPPED_KEYS: Final[frozenset[str]] = frozenset(
    {
        "secret",
        "secret_hash",
        "token",
        "access_token",
        "refresh_token",
        "password",
        "internal_error",
        "stack_trace",
        "api_key",
    }
)


class PublicWebhookPayload(BaseModel):
    """Versioned public outbound webhook event envelope."""

    version: str = "1.0"
    event_id: str
    event_type: str
    occurred_at: str
    data: dict[str, Any] = Field(default_factory=dict)


def _sanitize_dict(raw: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in raw.items():
        if k.lower() in _STRIPPED_KEYS or k.startswith("_"):
            continue
        cleaned[k] = _sanitize_dict(v) if isinstance(v, dict) else v
    return cleaned


def project_event(
    *,
    event_id: str,
    event_type: str,
    occurred_at: str,
    data: dict[str, Any],
) -> PublicWebhookPayload:
    """Project an internal event dict into a safe PublicWebhookPayload."""
    return PublicWebhookPayload(
        event_id=event_id,
        event_type=event_type,
        occurred_at=occurred_at,
        data=_sanitize_dict(data),
    )


__all__ = ["PublicWebhookPayload", "project_event"]
