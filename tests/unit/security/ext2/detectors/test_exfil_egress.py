"""Unit tests for outbound egress secret and PII scanner."""

from __future__ import annotations

from packages.security.ext2.detectors.exfil_egress import scan_egress_content


def test_egress_blocks_api_keys_private_keys_and_pii() -> None:
    assert scan_egress_content("AWS key AKIAIOSFODNN7EXAMPLE").allowed is False
    assert (
        scan_egress_content("Contact alice@example.com or 1-1007-00123-45-6").allowed
        is False
    )
    assert (
        scan_egress_content("-----BEGIN RSA PRIVATE KEY-----\nMIIE...").allowed is False
    )


def test_egress_allows_clean_output() -> None:
    res = scan_egress_content("Build succeeded: 42 tests passed in 1.2s.")
    assert res.allowed is True
    assert res.findings == ()
