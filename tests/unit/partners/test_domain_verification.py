"""Unit tests for custom domain DNS TXT verification and gating."""

from __future__ import annotations

import pytest

from packages.partners.domain_verification import (
    DomainNotVerifiedError,
    DomainVerificationService,
    InMemoryDnsResolver,
)


def test_unverified_domain_is_not_enabled() -> None:
    resolver = InMemoryDnsResolver()
    svc = DomainVerificationService(resolver=resolver)
    rec = svc.request_verification(partner_id="p-1", domain="ai.partner.example")

    assert svc.is_domain_enabled("ai.partner.example") is False
    with pytest.raises(DomainNotVerifiedError):
        svc.verify_and_issue_cert("ai.partner.example")
    assert svc.is_domain_enabled("ai.partner.example") is False

    resolver.records["_manus-challenge.ai.partner.example"] = [rec.challenge_token]
    verified = svc.verify_and_issue_cert("ai.partner.example")
    assert verified.verified is True
    assert verified.certificate_id is not None
    assert svc.is_domain_enabled("ai.partner.example") is True
