"""Unit tests for custom domain ownership verification and TLS cert issuance."""

from __future__ import annotations

import pytest

from packages.enterprise.network import (
    CustomDomainManager,
    DomainStatus,
    DomainVerificationError,
)


def test_cannot_issue_certificate_before_ownership_verification() -> None:
    mgr = CustomDomainManager()
    record = mgr.register_domain("org-1", "ai.acme.com")
    assert record.status == DomainStatus.pending_verification

    with pytest.raises(DomainVerificationError, match="pending_verification"):
        mgr.issue_certificate("org-1", "ai.acme.com")


def test_wrong_txt_record_fails_verification() -> None:
    mgr = CustomDomainManager()
    mgr.register_domain("org-1", "ai.acme.com")
    with pytest.raises(DomainVerificationError, match="TXT token not found"):
        mgr.verify_ownership("org-1", "ai.acme.com", ["wrong-token"])


def test_verified_domain_issues_tls_certificate() -> None:
    mgr = CustomDomainManager()
    record = mgr.register_domain("org-1", "ai.acme.com")
    verified = mgr.verify_ownership(
        "org-1", "ai.acme.com", [record.challenge.txt_record_value]
    )
    assert verified.status == DomainStatus.verified

    cert = mgr.issue_certificate("org-1", "ai.acme.com", validity_days=90)
    assert cert.domain == "ai.acme.com"
    assert len(cert.fingerprint_sha256) == 64
    updated = mgr.get_domain("org-1", "ai.acme.com")
    assert updated is not None
    assert updated.status == DomainStatus.cert_issued
