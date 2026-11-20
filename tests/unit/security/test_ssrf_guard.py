"""Unit and SSRF attack tests for `packages/security/ssrf_guard.py`.

Tests decimal/octal/hex/IPv6-mapped IP obfuscation, blocked internal hostnames,
single-lookup DNS pinning against DNS rebinding, and redirect target checks.
"""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.security.ssrf_guard import (
    parse_ip_literal,
    validate_redirect_chain,
    validate_redirect_target,
    validate_url,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


@pytest.mark.parametrize(
    "obfuscated_url",
    [
        "http://127.0.0.1/admin",
        "http://127.1/",
        "http://2130706433/",
        "http://0177.0.0.1/",
        "http://017700000001/",
        "http://0x7f.0.0.1/",
        "http://0x7f000001/",
        "http://2852039166/latest/meta-data/",
        "http://0251.0376.0251.0376/",
        "http://0xa9fea9fe/latest/meta-data/",
        "http://[::1]:8080/",
        "http://[::ffff:127.0.0.1]/",
        "http://[::ffff:169.254.169.254]/latest/",
        "http://[fe80::1]/",
        "http://[fd00:ec2::254]/latest/meta-data/",
        "http://localhost:8000/v1/health",
        "http://LOCALHOST./metrics",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://metadata.azure.internal/metadata/instance",
        "http://searxng.internal:8080/search",
        "http://api.kube.local/",
        "http://backend.default.svc.cluster.local/",
        "file:///etc/passwd",
        "gopher://127.0.0.1:6379/_INFO",
        "https://user:secret@example.com/",
    ],
)
def test_ssrf_schemes_hostnames_and_obfuscated_ips_blocked(
    obfuscated_url: str,
) -> None:
    """SSRF guard blocks bad schemes, userinfo, metadata hosts, and weird IPs."""
    with pytest.raises(AppError) as exc_info:
        validate_url(obfuscated_url, resolver=lambda _h, _p: ["93.184.216.34"])
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED


def test_parse_ip_literal_normalizes_decimal_octal_hex() -> None:
    """Obfuscated decimal, octal, and hex literals resolve cleanly to real IPs."""
    assert str(parse_ip_literal("2130706433")) == "127.0.0.1"
    assert str(parse_ip_literal("0177.0.0.1")) == "127.0.0.1"
    assert str(parse_ip_literal("0x7f.0.0.1")) == "127.0.0.1"
    assert str(parse_ip_literal("2852039166")) == "169.254.169.254"
    assert str(parse_ip_literal("::ffff:169.254.169.254")) == "169.254.169.254"
    assert parse_ip_literal("example.com") is None


def test_dns_pinning_prevents_rebinding_and_blocks_mixed_answers() -> None:
    """Resolver runs once per validation; mixed public+private records are rejected."""
    calls = 0

    def public_then_private(_host: str, _port: int) -> list[str]:
        nonlocal calls
        calls += 1
        if calls == 1:
            return ["93.184.216.34"]
        return ["127.0.0.1"]

    pinned = validate_url("https://rebind.example/data", resolver=public_then_private)
    assert calls == 1
    assert pinned.pinned_ip == "93.184.216.34"
    assert pinned.port == 443

    # Mixed DNS response containing any private IP must fail closed
    with pytest.raises(AppError):
        validate_url(
            "https://dual.example/",
            resolver=lambda _h, _p: ["93.184.216.34", "10.0.0.2"],
        )


def test_redirect_to_private_or_excessive_hops_blocked() -> None:
    """Redirect hops resolving to private/metadata endpoints or exceeding limit fail."""
    pub_resolver = lambda _h, _p: ["93.184.216.34"]  # noqa: E731
    ok = validate_redirect_target(
        "https://example.com/start", "/next", resolver=pub_resolver
    )
    assert ok.url == "https://example.com/next"

    with pytest.raises(AppError):
        validate_redirect_target(
            "https://example.com/start",
            "http://169.254.169.254/latest/meta-data/",
            resolver=pub_resolver,
        )

    with pytest.raises(AppError):
        validate_redirect_chain(
            [
                "https://example.com/1",
                "https://example.com/2",
                "http://127.0.0.1:8080/internal",
            ],
            resolver=pub_resolver,
        )

    with pytest.raises(AppError):
        validate_redirect_chain(
            [f"https://example.com/{i}" for i in range(5)],
            resolver=pub_resolver,
            max_redirects=2,
        )
