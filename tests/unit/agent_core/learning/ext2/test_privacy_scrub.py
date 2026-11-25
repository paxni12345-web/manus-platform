"""Unit tests for privacy_scrub verifying PII and secret removal."""

from __future__ import annotations

from packages.agent_core.learning.ext2.privacy_scrub import (
    contains_pii,
    scrub_dict,
    scrub_text,
)


def test_scrub_text_removes_all_pii_categories() -> None:
    raw = (
        "Contact alice@example.com or +66 81-234-5678, "
        "Thai ID 1-2345-67890-12-3 (or 1234567890123), "
        "acct: 9876543210, "
        "link https://private.example.com/doc?token=abc, "
        "header Bearer sk-1234567890abcdef."
    )
    cleaned = scrub_text(raw)
    assert "alice@example.com" not in cleaned
    assert "081" not in cleaned and "5678" not in cleaned
    assert "1-2345-67890-12-3" not in cleaned
    assert "1234567890123" not in cleaned
    assert "9876543210" not in cleaned
    assert "https://private.example.com" not in cleaned
    assert "sk-1234567890abcdef" not in cleaned
    assert not contains_pii(cleaned)


def test_scrub_dict_handles_nested_structures() -> None:
    payload = {
        "user": "bob@company.co.th",
        "steps": [{"note": "Call 089-111-2222", "url": "https://secret.local/1"}],
    }
    cleaned = scrub_dict(payload)
    assert cleaned["user"] == "[REDACTED_EMAIL]"
    assert cleaned["steps"][0]["note"] == "Call [REDACTED_PHONE]"
    assert cleaned["steps"][0]["url"] == "[REDACTED_URL]"
