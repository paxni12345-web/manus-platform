"""Outbound webhook endpoint and delivery retry tracking contracts.

Callers: packages/notifications/webhooks, db webhook_repo, API webhook_endpoints.
Constraints: Outbound webhook URLs are strictly restricted to https://.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import UlidStr, UtcDateTime


class DeliveryStatus(StrEnum):
    """Delivery lifecycle state for an outbound webhook attempt."""

    pending = "pending"
    delivered = "delivered"
    failed = "failed"
    dead_letter = "dead_letter"


class WebhookEndpoint(BaseModel):
    """Registered customer HTTPS webhook subscription."""

    id: UlidStr
    owner_type: Literal["user", "org"] = "user"
    owner_id: UlidStr
    url: str = Field(min_length=9, max_length=2048)
    secret_ref: str = Field(min_length=1, max_length=255)
    events: list[str] = Field(default_factory=list)
    active: bool = True

    @field_validator("url")
    @classmethod
    def _require_https(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("WebhookEndpoint url must use https://")
        return value


class WebhookDelivery(BaseModel):
    """Recorded delivery attempt and retry metadata for a webhook event."""

    id: UlidStr
    endpoint_id: UlidStr
    event_id: str = Field(min_length=1)
    attempt: int = Field(default=1, ge=1)
    status: DeliveryStatus = DeliveryStatus.pending
    response_code: int | None = Field(default=None, ge=100, le=599)
    next_retry_at: UtcDateTime | None = None


__all__ = [
    "DeliveryStatus",
    "WebhookDelivery",
    "WebhookEndpoint",
]
