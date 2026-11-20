"""Unit tests for scripts/loc_report.py LOC scanning, filtering, and CLI flags.

Target: scripts/loc_report.py.
Constraints: Pure filesystem tests using pytest tmp_path without modifying repo files.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.loc_report import count_lines, main, scan_loc


def _write_lines(path: Path, line_count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(f"x_{i} = {i}" for i in range(line_count))
    path.write_text(f"{body}\n" if line_count > 0 else "", encoding="utf-8")


def test_loc_report_counts_lines_and_summarizes_modules(tmp_path: Path) -> None:
    """scan_loc counts .py/.ts/.tsx lines accurately and aggregates per module."""
    _write_lines(tmp_path / "packages" / "contracts" / "task.py", 12)
    _write_lines(tmp_path / "packages" / "contracts" / "api.py", 8)
    _write_lines(tmp_path / "apps" / "web" / "page.tsx", 15)
    _write_lines(tmp_path / "helper.ts", 5)

    assert count_lines(tmp_path / "helper.ts") == 5

    report = scan_loc(tmp_path, max_loc=300)
    assert report.total_files == 4
    assert report.total_lines == 40
    assert report.violations == ()

    by_module = {m.module: m for m in report.modules}
    assert by_module["contracts"].file_count == 2
    assert by_module["contracts"].total_lines == 20
    assert by_module["contracts"].max_lines == 12
    assert by_module["web"].file_count == 1
    assert by_module["web"].total_lines == 15
    assert by_module["root"].file_count == 1
    assert by_module["root"].total_lines == 5


def test_loc_report_flags_files_exceeding_max_loc(tmp_path: Path) -> None:
    """Files strictly above max_loc are flagged while exact max_loc passes."""
    _write_lines(tmp_path / "packages" / "core" / "exact.py", 300)
    _write_lines(tmp_path / "packages" / "core" / "too_long.py", 301)

    report = scan_loc(tmp_path, max_loc=300)
    assert report.total_files == 2
    assert len(report.violations) == 1
    assert report.violations[0].path == "packages/core/too_long.py"
    assert report.violations[0].lines == 301
    assert report.violations[0].exceeds_limit is True

    by_module = {m.module: m for m in report.modules}
    assert by_module["core"].violations_count == 1


def test_loc_report_ignores_excluded_dirs(tmp_path: Path) -> None:
    """Excluded virtualenvs, build outputs, caches, and data dirs are skipped."""
    _write_lines(tmp_path / "packages" / "ok.py", 10)
    for ignored in (
        ".venv",
        "node_modules",
        "__pycache__",
        ".git",
        ".next",
        "dist",
        "build",
        "data",
    ):
        _write_lines(tmp_path / ignored / "big.py", 500)
        _write_lines(tmp_path / "apps" / "web" / ignored / "big.ts", 500)

    report = scan_loc(tmp_path, max_loc=300)
    assert report.total_files == 1
    assert report.total_lines == 10
    assert report.violations == ()


def test_loc_report_ignores_non_code_extensions(tmp_path: Path) -> None:
    """Non-code docs, JSON, and stylesheet files are excluded by default extensions."""
    _write_lines(tmp_path / "packages" / "ok.ts", 20)
    _write_lines(tmp_path / "README.md", 600)
    _write_lines(tmp_path / "styles.css", 500)
    (tmp_path / "docs" / "plan").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs" / "plan" / "manifest.json").write_text(
        json.dumps(
            {"files": [{"path": f"f{i}.py", "module": "m"} for i in range(400)]},
            indent=2,
        ),
        encoding="utf-8",
    )

    report = scan_loc(tmp_path, max_loc=300)
    assert report.total_files == 1
    assert report.files[0].path == "packages/ok.ts"


def test_loc_report_uses_manifest_module_mapping_and_manifest_only(
    tmp_path: Path,
) -> None:
    """Manifest module names override prefix inference; manifest_only filters extras."""
    _write_lines(tmp_path / "packages" / "tools" / "web_search" / "tool.py", 18)
    _write_lines(tmp_path / "packages" / "tools" / "extra.py", 40)
    manifest_file = tmp_path / "manifest.json"
    manifest_file.write_text(
        json.dumps(
            {
                "files": [
                    {
                        "path": "packages/tools/web_search/tool.py",
                        "module": "tools-base",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    report = scan_loc(tmp_path, manifest_path=manifest_file, manifest_only=True)
    assert report.total_files == 1
    assert report.files[0].path == "packages/tools/web_search/tool.py"
    assert report.files[0].module == "tools-base"


def test_loc_report_cli_strict_exit_code_and_json_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI --strict exits 1 on violations and --json emits structured report."""
    _write_lines(tmp_path / "packages" / "mod" / "a.py", 11)

    fail_code = main(["--root", str(tmp_path), "--max-loc", "10", "--strict", "--json"])
    assert fail_code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["violations_count"] == 1
    assert payload["violations"][0]["path"] == "packages/mod/a.py"

    pass_code = main(["--root", str(tmp_path), "--max-loc", "11", "--strict"])
    assert pass_code == 0
    stdout = capsys.readouterr().out
    assert "All scanned files are within <= 11 LOC." in stdout


def test_loc_report_rejects_non_positive_max_loc(tmp_path: Path) -> None:
    """Passing --max-loc <= 0 fails fast with SystemExit(2)."""
    with pytest.raises(SystemExit) as exc_info:
        main(["--root", str(tmp_path), "--max-loc", "0"])
    assert exc_info.value.code == 2
