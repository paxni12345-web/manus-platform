"""Reactive trigger adapters (webhook, email, connector_event) and rate limiting."""

from __future__ import annotations

from packages.scheduler.triggers.connector_event import normalize_connector_event
from packages.scheduler.triggers.email import EmailEvent, match_email_trigger
from packages.scheduler.triggers.rate_limit import TriggerRateLimiter
from packages.scheduler.triggers.webhook import (
    WebhookTriggerEvent,
    verify_webhook_trigger,
)

__all__ = [
    "EmailEvent",
    "TriggerRateLimiter",
    "WebhookTriggerEvent",
    "match_email_trigger",
    "normalize_connector_event",
    "verify_webhook_trigger",
]
