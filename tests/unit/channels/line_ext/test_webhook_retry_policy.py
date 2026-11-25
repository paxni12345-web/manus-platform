"""Unit tests for packages.channels.line_ext.webhook_retry_policy."""

from __future__ import annotations

from packages.channels.line_ext.webhook_retry_policy import WebhookDeduplicator


def test_webhook_deduplicator_prevents_duplicate_jobs_on_redelivery() -> None:
    dedup = WebhookDeduplicator(ttl_seconds=300)
    first = dedup.check_and_record("wh-event-001", is_redelivery=False)
    assert first.is_duplicate is False
    assert first.should_enqueue is True
    assert first.http_status == 200

    redelivery = dedup.check_and_record("wh-event-001", is_redelivery=True)
    assert redelivery.is_duplicate is True
    assert redelivery.should_enqueue is False
    assert redelivery.http_status == 200
