"""Security test: webhook trigger rejects invalid/tampered HMAC signatures."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.scheduler.triggers.webhook import verify_webhook_trigger


@pytest.mark.security
def test_webhook_signature_rejects_missing_or_tampered_hmac() -> None:
    secret = "whsec_prod_key"
    body = b'{"action":"delete_all"}'
    valid_sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    ev = verify_webhook_trigger(
        trigger_id="t1", secret=secret, signature_header=valid_sig, raw_body=body
    )
    assert ev.payload["action"] == "delete_all"

    for bad_sig in ["", "sha256=0000", valid_sig[:-2] + "ff"]:
        with pytest.raises(AppError) as exc_info:
            verify_webhook_trigger(
                trigger_id="t1", secret=secret, signature_header=bad_sig, raw_body=body
            )
        assert exc_info.value.code == ErrorCode.TRIGGER_SIGNATURE_INVALID
