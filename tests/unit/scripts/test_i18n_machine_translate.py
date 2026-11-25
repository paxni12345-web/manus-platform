"""Unit tests for scripts/i18n_machine_translate.py."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.i18n_machine_translate import (
    fill_missing_translations,
    main,
    sync_catalog_file,
)


def test_fills_only_missing_keys_and_preserves_existing() -> None:
    ref = {
        "common": {
            "save": "Save",
            "welcome": "Welcome, {name}",
        },
        "errors": {
            "forbidden": "Permission denied for {resource}",
        },
    }
    target = {
        "common": {
            "save": "บันทึกแล้ว (ห้ามทับ)",
        }
    }

    calls: list[str] = []

    def fake_translate(text: str, loc: str, key: str) -> str:
        calls.append(key)
        return f"[{loc}] {text}"

    merged, report = fill_missing_translations(
        ref,
        target,
        target_locale="ar",
        translator=fake_translate,
        reviewed=False,
    )

    assert merged["common"]["save"] == "บันทึกแล้ว (ห้ามทับ)"
    assert merged["common"]["welcome"] == "[ar] Welcome, {name}"
    assert merged["errors"]["forbidden"] == "[ar] Permission denied for {resource}"
    assert report.added_keys == ("common.welcome", "errors.forbidden")
    assert report.skipped_existing == 1
    assert report.skipped_reviewed is False
    assert calls == ["common.welcome", "errors.forbidden"]


def test_skips_reviewed_catalog_completely() -> None:
    ref = {"common": {"hello": "Hello", "bye": "Bye"}}
    target = {"common": {"hello": "สวัสดี"}}

    def fail_if_called(_text: str, _loc: str, _key: str) -> str:
        raise AssertionError("Translator must not run on reviewed catalogs")

    merged, report = fill_missing_translations(
        ref,
        target,
        target_locale="th",
        translator=fail_if_called,
        reviewed=True,
    )

    assert merged == target
    assert report.added_keys == ()
    assert report.skipped_reviewed is True


def test_rejects_broken_placeholders() -> None:
    ref = {"tasks": {"step": "Running step {done} of {total}"}}
    with pytest.raises(ValueError, match="Placeholder mismatch"):
        fill_missing_translations(
            ref,
            {},
            target_locale="ko",
            translator=lambda _t, _l, _k: "Broken translation {done}",
        )


def test_sync_catalog_file_dry_run_and_cli(tmp_path: Path) -> None:
    ref_file = tmp_path / "en.yaml"
    tgt_file = tmp_path / "ar.yaml"
    ref_file.write_text("greet: 'Hi {name}'\nbye: 'Bye'\n", encoding="utf-8")
    tgt_file.write_text("greet: 'مرحبا {name}'\n", encoding="utf-8")

    dry = sync_catalog_file(
        ref_file,
        tgt_file,
        target_locale="ar",
        translator=lambda t, loc, _k: f"[{loc}] {t}",
        dry_run=True,
    )
    assert dry.added_keys == ("bye",)
    assert "bye" not in tgt_file.read_text(encoding="utf-8")

    rc = main(
        [
            "--ref",
            str(ref_file),
            "--target",
            str(tgt_file),
            "--locale",
            "ar",
        ]
    )
    assert rc == 0
    assert "bye: '[ar] Bye'" in tgt_file.read_text(encoding="utf-8")
    assert json.loads(json.dumps({"ok": True}))["ok"] is True
