"""Unit tests for WebhookEndpoint and WebhookDelivery contracts.

Target: packages/contracts/webhook_out.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_ulid
from packages.contracts.webhook_out import (
    DeliveryStatus,
    WebhookDelivery,
    WebhookEndpoint,
)


def test_webhook_endpoint_requires_https_url() -> None:
    """WebhookEndpoint accepts https:// and rejects http:// or other schemes."""
    ep = WebhookEndpoint(
        id=new_ulid(),
        owner_id=new_ulid(),
        url="https://hooks.example.com/manus",
        secret_ref="WH_SECRET_1",
        events=["task.done", "task.failed"],
    )
    assert ep.active is True

    with pytest.raises(ValidationError, match="https://"):
        WebhookEndpoint(
            id=new_ulid(),
            owner_id=new_ulid(),
            url="http://hooks.example.com/manus",
            secret_ref="WH_SECRET_1",
        )

    delivery = WebhookDelivery(
        id=new_ulid(),
        endpoint_id=ep.id,
        event_id=new_ulid(),
        attempt=2,
        status=DeliveryStatus.delivered,
        response_code=200,
    )
    assert delivery.status == DeliveryStatus.delivered
