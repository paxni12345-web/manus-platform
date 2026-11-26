"""Unit tests for Thai & English PII, secret, and named-entity redaction."""

from __future__ import annotations

from packages.mlops.capture.redaction import TrajectoryRedactor


def _make_valid_thai_id(prefix12: str) -> str:
    weighted = sum(int(prefix12[i]) * (13 - i) for i in range(12))
    check = (11 - (weighted % 11)) % 10
    return f"{prefix12}{check}"


def test_thai_and_english_pii_completely_redacted() -> None:
    thai_id = _make_valid_thai_id("110170020345")
    redactor = TrajectoryRedactor(extra_entities=("ProjectPhoenix",))
    raw = (
        f"คุณสมชาย ใจดี เลขบัตร {thai_id} โทร 081-234-5678 "
        f"ติดต่อ Mr. John Smith ที่ john.smith@acme.co.th "
        f"key=sk-proj-abcdefghijklmnop1234"
    )
    res = redactor.redact_text(raw)
    assert res.redacted is True
    assert thai_id not in res.text
    assert "081-234-5678" not in res.text
    assert "john.smith@acme.co.th" not in res.text
    assert "sk-proj-abcdefghijklmnop1234" not in res.text
    assert "สมชาย" not in res.text
    assert "John Smith" not in res.text
    assert "[THAI_ID_REDACTED]" in res.text
    assert "[PHONE_REDACTED]" in res.text
    assert "[EMAIL_REDACTED]" in res.text
    assert "[PERSON_REDACTED]" in res.text


def test_recursive_payload_redaction() -> None:
    redactor = TrajectoryRedactor()
    payload = {
        "messages": ["Call +66 89 111 2222", "Email a@b.com"],
        "meta": {"note": "Dr. Jane Doe"},
    }
    cleaned = redactor.redact_payload(payload)
    assert "+66 89 111 2222" not in cleaned["messages"][0]
    assert "a@b.com" not in cleaned["messages"][1]
    assert "Jane Doe" not in cleaned["meta"]["note"]
