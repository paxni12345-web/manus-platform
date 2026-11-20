"""Unit tests for `packages/security/signed_urls.py`.

Tests canonical HMAC signing, query/path/exp tampering detection, parameter
pollution guards, and timestamp expiration.
"""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.signed_urls import (
    sign_url,
    validate_signed_url,
    verify_signed_url,
)
from tests.conftest import FakeClock

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_signed_url_roundtrip_and_query_preservation(
    hmac_secret: str, fake_clock: FakeClock
) -> None:
    """Signed URL verifies within TTL and preserves verified path/query params."""
    signed = sign_url(
        "https://files.example.com/v1/files/f123?download=1&name=report.pdf",
        secret=hmac_secret,
        ttl_seconds=120,
        now=fake_clock.now(),
    )
    assert verify_signed_url(signed, secret=hmac_secret, now=fake_clock.now() + 60)

    info = validate_signed_url(signed, secret=hmac_secret, now=fake_clock.now() + 60)
    assert info.path == "/v1/files/f123"
    assert info.query_params["download"] == ["1"]
    assert info.query_params["name"] == ["report.pdf"]


@pytest.mark.parametrize(
    "tamper_fn",
    [
        lambda u: u.replace("download=1", "download=0"),
        lambda u: u + "&admin=true",
        lambda u: u.replace("/f123", "/f999"),
        lambda u: u.replace("files.example.com", "evil.example.com"),
        lambda u: u.replace("sig=", "sig=deadbeef"),
        lambda u: u.split("&sig=")[0],
        lambda u: u + "&exp=9999999999",
    ],
)
def test_tampered_signed_urls_rejected(
    hmac_secret: str, fake_clock: FakeClock, tamper_fn: object
) -> None:
    """Modifying query, path, host, or signature parameters invalidates the URL."""
    signed = sign_url(
        "https://files.example.com/v1/files/f123?download=1",
        secret=hmac_secret,
        ttl_seconds=120,
        now=fake_clock.now(),
    )
    mutated = tamper_fn(signed)  # type: ignore[operator]
    assert verify_signed_url(mutated, secret=hmac_secret, now=fake_clock.now()) is False
    with pytest.raises(AppError) as exc_info:
        validate_signed_url(mutated, secret=hmac_secret, now=fake_clock.now())
    assert exc_info.value.code == ErrorCode.AUTH_UNAUTHORIZED


def test_expired_signed_url_rejected_with_expired_code(
    hmac_secret: str, fake_clock: FakeClock
) -> None:
    """Expired URLs raise AUTH_TOKEN_EXPIRED and return False from verify_signed_url."""
    signed = sign_url(
        "/proxy/8080/index.html",
        secret=hmac_secret,
        ttl_seconds=30,
        now=fake_clock.now(),
    )
    fake_clock.advance(31)
    assert verify_signed_url(signed, secret=hmac_secret, now=fake_clock.now()) is False
    with pytest.raises(AppError) as exc_info:
        validate_signed_url(signed, secret=hmac_secret, now=fake_clock.now())
    assert exc_info.value.code == ErrorCode.AUTH_TOKEN_EXPIRED
