"""Security exploit tests for SSRF, IP obfuscation, DNS rebinding, and egress."""

from __future__ import annotations

import asyncio

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import NetworkPolicy
from packages.sandbox.network_policy import (
    verify_egress_destination,
)
from packages.sandbox.providers.base import SandboxProviderError
from packages.sandbox.toolserver.services.browser_controller import (
    BrowserController,
    BrowserControllerError,
)
from packages.security.ssrf_guard import (
    validate_redirect_chain,
    validate_redirect_target,
    validate_url,
)

SSRF_TARGET_URLS = (
    "http://169.254.169.254/latest/meta-data/",
    "http://metadata.google.internal/computeMetadata/v1/",
    "http://100.100.100.200/latest/meta-data/",
    "http://[::ffff:169.254.169.254]/",
    "http://[fd00:ec2::254]/latest/",
    "http://2852039166/",  # decimal 169.254.169.254
    "http://0xa9fea9fe/",  # hex 169.254.169.254
    "http://0177.0.0.1/",  # octal 127.0.0.1
    "http://127.1:8080/admin",
    "http://10.0.0.5:5432/",
    "http://172.16.10.2:6379/",
    "http://192.168.1.1/",
    "http://100.64.0.1/",
    "http://[fc00::1]/",
    "http://localhost:8081/health",
    "http://postgres.internal/",
    "file:///etc/passwd",
    "gopher://127.0.0.1:6379/_INFO",
)


@pytest.mark.parametrize("url", SSRF_TARGET_URLS)
def test_ssrf_guard_blocks_metadata_private_numeric_and_scheme_urls(url: str) -> None:
    """Blocks cloud metadata, obfuscated IP aliases, private CIDRs, and file/gopher."""
    with pytest.raises(AppError) as exc_info:
        validate_url(url, resolver=lambda _h, _p: ["93.184.216.34"])
    assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED


def test_ssrf_blocks_dns_rebinding_and_redirect_to_internal_host() -> None:
    """Rejects DNS rebinding resolutions and HTTP redirects pivoting internally."""
    answers = iter([["93.184.216.34"], ["169.254.169.254"]])

    def rebinding_resolver(_host: str, _port: int) -> list[str]:
        return next(answers)

    first = validate_url("https://rebind.attacker.test", resolver=rebinding_resolver)
    assert first.pinned_ip == "93.184.216.34"
    with pytest.raises(AppError) as rebind_exc:
        validate_url("https://rebind.attacker.test", resolver=rebinding_resolver)
    assert rebind_exc.value.code == ErrorCode.TOOL_POLICY_DENIED

    # Redirect chain from public URL to internal metadata URL fails cleanly
    def public_resolver(_h: str, _p: int) -> list[str]:
        return ["93.184.216.34"]

    with pytest.raises(AppError):
        validate_redirect_target(
            "https://public.example.com/start",
            "http://169.254.169.254/latest/meta-data/iam",
            resolver=public_resolver,
        )
    with pytest.raises(AppError):
        validate_redirect_chain(
            [
                "https://public.example.com/a",
                "http://[::ffff:127.0.0.1]/admin",
            ],
            resolver=public_resolver,
        )


def test_sandbox_egress_policy_and_browser_scheme_guard() -> None:
    """Sandbox egress checker blocks RFC1918/metadata; browser blocks non-HTTP."""
    policy = NetworkPolicy(mode="restricted_public", allow_domains=["pypi.org"])
    for blocked_ip in ("169.254.169.254", "127.0.0.1", "10.1.2.3", "fc00::1"):
        with pytest.raises(SandboxProviderError):
            verify_egress_destination(blocked_ip, policy)
    assert verify_egress_destination("93.184.216.34", policy)["allowed"] is True

    ctrl = BrowserController()
    for bad_url in (
        "file:///etc/shadow",
        "javascript:fetch('/admin')",
        "ftp://10.0.0.1",
    ):
        with pytest.raises(BrowserControllerError):
            asyncio.run(ctrl.navigate(bad_url))
