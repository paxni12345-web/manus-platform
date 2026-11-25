"""Unit tests for packages.thai.address.normalizer."""

from __future__ import annotations

from packages.thai.address.normalizer import normalize_thai_address


def test_normalize_thai_address_consistent_format() -> None:
    raw1 = "123 ถ.สีลม แขวงสีลม เขตบางรัก กทม."
    raw2 = "123 ถนนสีลม แขวงสีลม เขตบางรัก กรุงเทพมหานคร 10500"
    assert normalize_thai_address(raw1) == normalize_thai_address(raw2)
    assert normalize_thai_address(raw1).endswith("10500")
