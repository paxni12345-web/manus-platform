"""Unit tests for `packages.platform.retention.anonymizer`."""

from __future__ import annotations

from packages.platform.retention.anonymizer import anonymize_record


def test_anonymizer_strips_all_pii_fields() -> None:
    raw = {
        "user_id": "usr-real-1",
        "email": "alice@example.com",
        "name": "Alice",
        "ip_address": "1.2.3.4",
        "action": "task.create",
        "cost_usd": "0.15",
    }
    anon = anonymize_record(raw)
    assert anon["email"] == "[ANONYMIZED]"
    assert anon["name"] == "[ANONYMIZED]"
    assert anon["ip_address"] == "[ANONYMIZED]"
    assert anon["user_id"].startswith("anon_")
    assert anon["user_id"] != "usr-real-1"
    assert anon["action"] == "task.create"
