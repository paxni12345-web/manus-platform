"""Unit tests for scripts.check_sdk_parity."""

from __future__ import annotations

from pathlib import Path

from scripts.check_sdk_parity import SDK_DIR_TO_LANG, check_parity, main


def _populate_sdks(root: Path, *, skip_go_schedules: bool = False) -> None:
    resources = ("tasks", "files", "events", "extensions", "org", "schedules")
    for sdk_dir in SDK_DIR_TO_LANG:
        d = root / sdk_dir
        d.mkdir(parents=True, exist_ok=True)
        for res in resources:
            if skip_go_schedules and sdk_dir == "sdk-go" and res == "schedules":
                continue
            (d / f"{res}.txt").write_text("// ok\n", encoding="utf-8")


def test_check_parity_passes_when_all_languages_have_all_resources(
    tmp_path: Path,
) -> None:
    _populate_sdks(tmp_path, skip_go_schedules=False)
    report = check_parity(tmp_path)
    assert report.ok is True
    assert main(["--packages-dir", str(tmp_path)]) == 0


def test_check_parity_fails_when_a_language_misses_a_resource(tmp_path: Path) -> None:
    _populate_sdks(tmp_path, skip_go_schedules=True)
    report = check_parity(tmp_path)
    assert report.ok is False
    assert report.missing_by_language == {"go": ("schedules",)}
    assert main(["--packages-dir", str(tmp_path)]) == 1
