"""Unit tests for packages.thai.address.gazetteer."""

from __future__ import annotations

from packages.thai.address.gazetteer import (
    lookup_postal_code,
    validate_address_hierarchy,
)


def test_gazetteer_detects_mismatched_subdistrict_district() -> None:
    ok, err = validate_address_hierarchy(
        subdistrict="สีลม",
        district="วัฒนา",
        province="กรุงเทพมหานคร",
    )
    assert not ok
    assert err is not None

    ok_valid, err_valid = validate_address_hierarchy(
        subdistrict="สีลม",
        district="บางรัก",
        province="กรุงเทพมหานคร",
        postal_code="10500",
    )
    assert ok_valid
    assert err_valid is None
    assert lookup_postal_code(subdistrict="สีลม", district="บางรัก") == "10500"
