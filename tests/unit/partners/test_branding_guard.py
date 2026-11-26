"""Unit tests for white-label branding impersonation guard."""

from __future__ import annotations

from packages.partners.branding_guard import (
    BrandingDecision,
    screen_white_label_branding,
)


def test_impersonation_candidate_sent_to_human_review() -> None:
    res = screen_white_label_branding(
        brand_name="Manus Thailand Official",
        sender_email="support@partner.example.com",
    )
    assert res.decision == BrandingDecision.human_review
    assert any("manus" in r.lower() for r in res.reasons)


def test_clean_and_prohibited_brands() -> None:
    clean = screen_white_label_branding(
        brand_name="Siam Enterprise AI",
        sender_email="hello@siam-ai.example.com",
    )
    assert clean.decision == BrandingDecision.approved

    prohibited = screen_white_label_branding(
        brand_name="Bank of Thailand AI Portal",
        sender_email="info@portal.example.com",
    )
    assert prohibited.decision == BrandingDecision.rejected
