"""Unit tests for `packages.connectors.webhook_ingest`."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from packages.connectors.webhook_ingest import WebhookIngestor, WebhookSignatureError


def test_webhook_ingestor_verifies_hmac_and_blocks_replay() -> None:
    ingestor = WebhookIngestor(max_skew_seconds=300)
    secret = "whsec_test"
    body = b'{"action":"opened"}'
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

    ev = ingestor.verify_and_normalize(
        provider="github",
        secret=secret,
        raw_body=body,
        headers={
            "X-Hub-Signature-256": sig,
            "X-GitHub-Delivery": "deliv-1",
            "X-GitHub-Event": "pull_request",
        },
        payload={"action": "opened"},
    )
    assert ev.event_id == "deliv-1"
    assert ev.event_type == "pull_request"

    # Replay rejected
    with pytest.raises(WebhookSignatureError, match="Replayed"):
        ingestor.verify_and_normalize(
            provider="github",
            secret=secret,
            raw_body=body,
            headers={
                "X-Hub-Signature-256": sig,
                "X-GitHub-Delivery": "deliv-1",
                "X-GitHub-Event": "pull_request",
            },
            payload={"action": "opened"},
        )

    # Bad signature rejected
    with pytest.raises(WebhookSignatureError):
        ingestor.verify_and_normalize(
            provider="github",
            secret=secret,
            raw_body=body,
            headers={
                "X-Hub-Signature-256": "sha256=bad",
                "X-GitHub-Delivery": "deliv-2",
            },
            payload={"action": "opened"},
        )
