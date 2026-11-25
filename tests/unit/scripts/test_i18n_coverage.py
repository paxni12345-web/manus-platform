"""Unit tests for scripts/i18n_coverage.py."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.i18n_coverage import (
    check_catalogs_dir,
    compare_catalog,
    extract_placeholders,
    main,
)


def test_detects_missing_keys_and_placeholder_mismatches(tmp_path: Path) -> None:
    (tmp_path / "en.json").write_text(
        json.dumps(
            {
                "common": {
                    "hello": "Hello {name}",
                    "count": "Items: {count}",
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "th.json").write_text(
        json.dumps(
            {
                "common": {
                    "hello": "สวัสดี {user}",
                }
            }
        ),
        encoding="utf-8",
    )

    reports = check_catalogs_dir(tmp_path, reference_locale="en")
    assert len(reports) == 1
    th = reports[0]
    assert th.locale == "th"
    assert th.missing_keys == ["common.count"]
    assert th.placeholder_mismatches == ["common.hello"]
    assert th.coverage_pct == 50.0
    assert not th.ok
    assert main(["--catalogs-dir", str(tmp_path), "--ref", "en"]) == 1


def test_yaml_catalog_and_full_parity(tmp_path: Path) -> None:
    (tmp_path / "en.yaml").write_text(
        "greeting: 'Hi {name}'\nbye: 'Bye'\n",
        encoding="utf-8",
    )
    (tmp_path / "th.yaml").write_text(
        "greeting: 'สวัสดี {name}'\nbye: 'ลาก่อน'\n",
        encoding="utf-8",
    )

    reports = check_catalogs_dir(tmp_path, reference_locale="en")
    assert len(reports) == 1
    assert reports[0].ok
    assert reports[0].coverage_pct == 100.0
    assert extract_placeholders("Total {amount, number} for {user}") == (
        "amount",
        "user",
    )
    assert main(["--catalogs-dir", str(tmp_path), "--ref", "en", "--json"]) == 0


def test_compare_catalog_tracks_extra_keys() -> None:
    report = compare_catalog(
        "th",
        {"a": "Hi {x}"},
        {"a": "สวัสดี {x}", "extra": "เพิ่มเติม"},
    )
    assert report.ok
    assert report.extra_keys == ["extra"]
