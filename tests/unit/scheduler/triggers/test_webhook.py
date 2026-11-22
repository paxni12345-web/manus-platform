"""Unit tests for HMAC-verified, idempotent webhook trigger handler."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.scheduler.triggers.webhook import (
    WebhookDedupeStore,
    verify_webhook_trigger,
)


def test_verify_webhook_trigger_hmac_and_idempotency() -> None:
    secret = "whsec_test_123"
    body = b'{"event":"deploy","env":"prod"}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    store = WebhookDedupeStore()

    ev1 = verify_webhook_trigger(
        trigger_id="t1",
        secret=secret,
        signature_header=sig,
        raw_body=body,
        idempotency_key="deliv-1",
        dedupe_store=store,
    )
    assert ev1.duplicate is False
    assert ev1.payload["env"] == "prod"

    ev2 = verify_webhook_trigger(
        trigger_id="t1",
        secret=secret,
        signature_header=sig,
        raw_body=body,
        idempotency_key="deliv-1",
        dedupe_store=store,
    )
    assert ev2.duplicate is True

    with pytest.raises(AppError) as exc_bad:
        verify_webhook_trigger(
            trigger_id="t1",
            secret=secret,
            signature_header="sha256=deadbeef",
            raw_body=body,
        )
    assert exc_bad.value.code == ErrorCode.TRIGGER_SIGNATURE_INVALID
