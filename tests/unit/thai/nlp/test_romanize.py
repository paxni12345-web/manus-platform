"""Unit tests for packages.thai.nlp.romanize."""

from __future__ import annotations

from packages.thai.nlp.romanize import romanize_rtgs


def test_romanize_rtgs_standard_examples() -> None:
    assert romanize_rtgs("กรุงเทพมหานคร") == "krung thep maha nakhon"
    assert romanize_rtgs("ประเทศไทย") == "prathet thai"
    assert romanize_rtgs("เชียงใหม่") == "chiang mai"
    assert romanize_rtgs("ภูเก็ต") == "phuket"
    assert romanize_rtgs("") == ""
