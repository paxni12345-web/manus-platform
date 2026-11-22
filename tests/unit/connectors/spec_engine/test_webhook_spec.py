"""Unit tests for spec_engine.webhook_spec signature verification."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from packages.connectors.spec_engine.schema import SpecWebhookConfig
from packages.connectors.spec_engine.webhook_spec import SpecWebhookVerifier
from packages.connectors.webhook_ingest import WebhookSignatureError


def test_valid_hmac_passes_and_invalid_signature_rejected() -> None:
    cfg = SpecWebhookConfig(
        signature_header="X-Hub-Signature-256",
        algorithm="hmac-sha256",
        prefix="sha256=",
        event_id_path="id",
        event_type_path="event",
    )
    verifier = SpecWebhookVerifier("acme", cfg)
    secret = "whsec_test_123"
    body = b'{"id":"evt_1","event":"issue.created"}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    evt = verifier.verify_and_normalize(
        secret=secret,
        raw_body=body,
        headers={"X-Hub-Signature-256": sig},
        payload={"id": "evt_1", "event": "issue.created"},
    )
    assert evt.event_id == "evt_1"
    assert evt.event_type == "issue.created"

    with pytest.raises(WebhookSignatureError):
        verifier.verify_and_normalize(
            secret=secret,
            raw_body=body,
            headers={"X-Hub-Signature-256": "sha256=bad"},
            payload={"id": "evt_2", "event": "issue.created"},
        )
