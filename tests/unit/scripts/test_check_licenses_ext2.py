"""Unit tests for scripts/check_licenses_ext2.py.

Target: scripts/check_licenses_ext2.py.
Constraints: Pure offline tests using tmp_path; <= 120 LOC.
"""

from __future__ import annotations

import json
from pathlib import Path

from scripts.check_licenses_ext2 import LicenseItem, check_licenses, main


def test_compatible_licenses_pass() -> None:
    """Permissive licenses (MIT, Apache-2.0, OFL-1.1, CC-BY-4.0) pass."""
    items = [
        LicenseItem(name="httpx", kind="dependency", license_id="BSD-3-Clause"),
        LicenseItem(name="noto-sans-thai", kind="font", license_id="OFL-1.1"),
        LicenseItem(name="eval-corpus", kind="dataset", license_id="CC-BY-4.0"),
        LicenseItem(name="alpine-base", kind="image", license_id="MIT"),
    ]
    report = check_licenses(items)
    assert report.ok is True
    assert report.checked == 4
    assert report.violations == ()


def test_incompatible_licenses_fail() -> None:
    """Copyleft (GPL-3.0, AGPL-3.0) and unknown licenses are rejected."""
    items = [
        LicenseItem(name="ok-pkg", kind="dependency", license_id="MIT"),
        LicenseItem(name="gpl-pkg", kind="dependency", license_id="GPL-3.0"),
        LicenseItem(name="agpl-img", kind="image", license_id="AGPL-3.0"),
        LicenseItem(name="mystery-font", kind="font", license_id="UNKNOWN"),
    ]
    report = check_licenses(items)
    assert report.ok is False
    assert [v.name for v in report.violations] == [
        "gpl-pkg",
        "agpl-img",
        "mystery-font",
    ]


def test_cli_returns_nonzero_on_violation(tmp_path: Path) -> None:
    """CLI exits 1 when input JSON contains an incompatible license."""
    bad_file = tmp_path / "licenses.json"
    bad_file.write_text(
        json.dumps(
            {
                "items": [
                    {"name": "bad-lib", "kind": "dependency", "license": "AGPL-3.0"}
                ]
            }
        ),
        encoding="utf-8",
    )
    assert main(["--input", str(bad_file), "--json"]) == 1

    good_file = tmp_path / "good.json"
    good_file.write_text(
        json.dumps(
            {"items": [{"name": "good-lib", "kind": "dependency", "license": "MIT"}]}
        ),
        encoding="utf-8",
    )
    assert main(["--input", str(good_file)]) == 0
