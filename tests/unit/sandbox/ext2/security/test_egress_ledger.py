"""Tests for network egress anomaly detection."""

from __future__ import annotations

from packages.sandbox.ext2.security.egress_ledger import EgressLedger


def test_anomalous_egress_is_flagged() -> None:
    ledger = EgressLedger(
        max_bytes_per_domain=1_000,
        max_requests_per_domain=5,
        blocked_domains={"evil.example"},
    )
    ledger.record("sbx-1", "pypi.org", 200)
    ledger.record("sbx-1", "exfil.example", 2_500)
    ledger.record("sbx-1", "evil.example", 50)

    anomalies = ledger.detect_anomalies("sbx-1")
    by_domain = {a.domain: a.reason for a in anomalies}
    assert "pypi.org" not in by_domain
    assert by_domain["exfil.example"] == "volume_exceeded"
    assert by_domain["evil.example"] == "blocked_domain"
