"""Unit tests for `packages/security/secret_scrubber.py`.

Validates scrubbing of provider API tokens, JWTs, PEM private keys, DSN
credentials, configured secrets, SEARXNG_URL, and structured log dicts.
"""

from __future__ import annotations

import pytest
from pydantic import SecretStr

from packages.config.secrets import REDACTED_MASK, SecretsConfig
from packages.security.secret_scrubber import (
    SecretScrubber,
    scrub_secrets,
    scrub_structure,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


@pytest.mark.parametrize(
    ("raw_text", "secret_fragment"),
    [
        ("Anthropic key: sk-ant-api03-secretvalue1234567890", "sk-ant-"),
        ("OpenAI key: sk-proj-abcdef1234567890abcdef12", "sk-proj-"),
        ("Gemini key: AIzaSyDummyKeyValue123456789012345", "AIzaSy"),
        ("GitHub PAT: ghp_1234567890abcdef1234567890abcdef", "ghp_"),
        ("GitHub fine PAT: github_pat_1234567890abcdefghij1234567", "github_pat_"),
        ("Tavily key: tvly-dev-abcdef1234567890", "tvly-"),
        ("Brave key: BSA1234567890abcdefghij", "BSA1234"),
        ("AWS key: AKIAIOSFODNN7EXAMPLE", "AKIAIOSFODNN7EXAMPLE"),
        ("Header Authorization: Bearer tok.segment.value1234", "tok.segment"),
        ("Token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig123", "eyJzdWIi"),
        ("DB: postgresql://admin:superpass123@db.internal:5432/app", "superpass123"),
        ("Cache: redis://:redispass99@cache.internal:6379/0", "redispass99"),
        ("SEARXNG_URL=http://searxng.internal:8080/search", "searxng.internal"),
        ("openai_api_key: custom_secret_value_abc", "custom_secret_value_abc"),
        (
            "-----BEGIN RSA PRIVATE KEY-----\n"
            "MIIEowIBAAK\n"
            "-----END RSA PRIVATE KEY-----",
            "MIIEowIBAAK",
        ),
    ],
)
def test_secret_patterns_masked(raw_text: str, secret_fragment: str) -> None:
    """Every secret token, key, DSN password, and PEM body is redacted."""
    masked = scrub_secrets(raw_text)
    assert secret_fragment not in masked
    assert "***" in masked or REDACTED_MASK in masked


def test_configured_secrets_and_searxng_url_redacted() -> None:
    """Configured `SecretsConfig` literals and `SEARXNG_URL` hosts never leak."""
    cfg = SecretsConfig(
        anthropic_api_key=SecretStr("sk-ant-configured-secret-xyz987654"),
        searxng_secret_key=SecretStr("searxng-hmac-secret-value-xyz"),
    )
    msg = (
        "Failed query against http://searx-internal:8080/search "
        "host=searx-internal:8080 key=sk-ant-configured-secret-xyz987654 "
        "sig=searxng-hmac-secret-value-xyz"
    )
    cleaned = scrub_secrets(
        msg, secrets_config=cfg, searxng_url="http://searx-internal:8080"
    )
    assert "searx-internal" not in cleaned
    assert "sk-ant-configured" not in cleaned
    assert "searxng-hmac-secret" not in cleaned


def test_scrub_structure_and_benign_text_preserved() -> None:
    """Sensitive dictionary keys mask recursively; clean strings stay untouched."""
    payload = {
        "status": "ok",
        "api_key": "plaintext-token",
        "searxng_url": "http://10.0.0.5:8080",
        "nested": [{"token": "abc123", "count": 42}],
    }
    cleaned = scrub_structure(payload)
    assert cleaned["status"] == "ok"
    assert cleaned["api_key"] == REDACTED_MASK
    assert cleaned["searxng_url"] == REDACTED_MASK
    assert cleaned["nested"][0]["token"] == REDACTED_MASK
    assert cleaned["nested"][0]["count"] == 42

    benign = "Processing 25 rows from https://example.com/public/data.csv took 1.2s."
    assert SecretScrubber().scrub_text(benign) == benign
