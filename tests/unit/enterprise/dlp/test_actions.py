"""Unit tests for DLP enforcement actions and non-leaking explanations."""

from __future__ import annotations

from packages.contracts.enterprise import DlpAction, DlpFinding, DlpScanPoint
from packages.enterprise.dlp.actions import apply_dlp_action


def test_redact_and_block_never_expose_raw_sensitive_value() -> None:
    secret = "sk-supersecretkey1234567890"
    text = f"Here is my key {secret} inside text."
    start = text.index(secret)
    finding = DlpFinding(
        rule_id="r_secret",
        category="secret_api_key",
        scan_point=DlpScanPoint.user_prompt,
        action=DlpAction.redact,
        value_hash="a" * 64,
        redacted_preview="[REDACTED:secret_api_key]",
        start_offset=start,
        end_offset=start + len(secret),
    )

    redacted = apply_dlp_action(text, DlpAction.redact, [finding])
    assert redacted.allowed is True
    assert secret not in redacted.sanitized_text
    assert secret not in redacted.explanation

    blocked = apply_dlp_action(text, DlpAction.block, [finding])
    assert blocked.blocked is True
    assert blocked.allowed is False
    assert secret not in blocked.sanitized_text
    assert secret not in blocked.explanation
