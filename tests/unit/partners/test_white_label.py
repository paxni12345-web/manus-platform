"""Unit tests for white-label theme contrast validation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.contracts.marketplace import WhiteLabelTheme
from packages.partners.white_label import ContrastViolationError, WhiteLabelService


def test_low_contrast_theme_rejected_automatically() -> None:
    svc = WhiteLabelService()
    low_contrast = WhiteLabelTheme(
        partner_id="p-1",
        brand_name="BlurryCo",
        logo_url="https://cdn.example.com/logo.png",
        primary_hex="#2563EB",
        background_hex="#FFFFFF",
        text_hex="#CCCCCC",
    )
    with pytest.raises(ContrastViolationError):
        svc.set_theme(low_contrast)


def test_accessible_theme_accepted_with_computed_ratio() -> None:
    svc = WhiteLabelService()
    good = WhiteLabelTheme(
        partner_id="p-1",
        brand_name="SiamAI",
        logo_url="https://cdn.example.com/logo.png",
        primary_hex="#1D4ED8",
        background_hex="#FFFFFF",
        text_hex="#111827",
    )
    saved = svc.set_theme(good)
    assert saved.contrast_ratio >= Decimal("4.50")
    assert svc.get_theme("p-1") == saved
