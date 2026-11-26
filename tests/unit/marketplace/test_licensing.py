"""Unit tests for marketplace license compatibility checks."""

from __future__ import annotations

from packages.marketplace.licensing import check_license_compatibility


def test_compatible_permissive_licenses() -> None:
    res = check_license_compatibility("MIT", ("Apache-2.0", "BSD-3-Clause"))
    assert res.compatible is True
    assert res.warnings == ()


def test_incompatible_licenses_produce_warnings() -> None:
    res = check_license_compatibility("Commercial", ("GPL-3.0-only",))
    assert res.compatible is False
    assert any("Incompatible" in w for w in res.warnings)

    res2 = check_license_compatibility("Apache-2.0", ("GPL-2.0-only",))
    assert res2.compatible is False
    assert len(res2.warnings) == 1
