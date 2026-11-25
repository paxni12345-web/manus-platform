"""Unit tests for packages.thai.forms.disclaimer."""

from __future__ import annotations

from packages.thai.forms.disclaimer import (
    DISCLAIMER_TH,
    ensure_disclaimer,
    has_disclaimer,
)


def test_disclaimer_always_present_when_ensured() -> None:
    body = ensure_disclaimer("ร่างสัญญาจ้างทำของ")
    assert DISCLAIMER_TH in body
    assert has_disclaimer(body) is True
    assert ensure_disclaimer(body) == body
