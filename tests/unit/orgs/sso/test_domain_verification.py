"""Unit tests for packages/orgs/sso/domain_verification.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.orgs.sso.domain_verification import DomainVerificationService


def test_unverified_domain_cannot_use_sso_and_dns_txt_verifies() -> None:
    svc = DomainVerificationService()
    challenge = svc.create_challenge("org-1", "acme.com", token="tok-123")
    assert challenge.txt_record_name == "_manus-verify.acme.com"
    assert challenge.txt_value == "manus-sso-verify=tok-123"
    assert not svc.is_domain_verified("org-1", "acme.com")

    with pytest.raises(AppError) as exc_unverified:
        svc.require_verified_domain("org-1", "acme.com")
    assert exc_unverified.value.code == ErrorCode.ORG_PERMISSION_DENIED

    with pytest.raises(AppError) as exc_mismatch:
        svc.verify_domain("org-1", "acme.com", ["v=spf1 -all"])
    assert exc_mismatch.value.code == ErrorCode.ORG_PERMISSION_DENIED

    verified = svc.verify_domain(
        "org-1", "acme.com", ["v=spf1 -all", "manus-sso-verify=tok-123"]
    )
    assert verified.is_verified
    assert svc.is_domain_verified("org-1", "acme.com")
    svc.require_verified_domain("org-1", "acme.com")
