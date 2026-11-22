"""Unit tests for scripts/check_manifest.py manifest and layer validator.

Target: scripts/check_manifest.py.
Constraints: Uses tmp_path fixtures for DAG, layers, ignores, and PROGRESS.md.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.check_manifest import main, validate_manifest

pytestmark = pytest.mark.unit


def _write_repo(
    tmp_path: Path,
    entries: list[dict[str, Any]],
    *,
    disk_files: list[str] | None = None,
) -> Path:
    manifest_path = tmp_path / "docs" / "plan" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps({"files": entries}), encoding="utf-8")

    files_to_create = ["docs/plan/manifest.json"]
    if disk_files is None:
        files_to_create.extend(e["path"] for e in entries)
    else:
        files_to_create.extend(disk_files)

    for rel in set(files_to_create):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text("# stub\n", encoding="utf-8")
    return manifest_path


def _e(
    p: str,
    ly: str,
    dp: list[str] | None = None,
    *,
    b: str = "B01",
    s: str = "written",
    k: str = "source",
) -> dict[str, Any]:
    return {
        "path": p,
        "layer": ly,
        "kind": k,
        "batch": b,
        "status": s,
        "depends_on": dp or [],
    }


def _base_entries() -> list[dict[str, Any]]:
    return [
        _e("docs/plan/manifest.json", "docs", k="config_doc_asset"),
        _e("packages/contracts/a.py", "contracts"),
        _e("packages/db/b.py", "db", ["packages/contracts/a.py"], b="B02"),
    ]


def test_valid_manifest_passes_and_allow_planned_handles_missing(
    tmp_path: Path,
) -> None:
    """Valid manifests pass; planned-missing requires --allow-planned."""
    entries = _base_entries()
    entries.append(
        {
            "path": "packages/api/planned.py",
            "layer": "api",
            "kind": "source",
            "batch": "B02",
            "status": "planned",
            "depends_on": ["packages/db/b.py"],
        }
    )
    manifest_path = _write_repo(
        tmp_path,
        entries,
        disk_files=["packages/contracts/a.py", "packages/db/b.py"],
    )
    report = validate_manifest(tmp_path, manifest_path)
    assert report.written_count == 3
    assert report.planned_count == 1
    assert report.has_errors(allow_planned=False) is True
    assert report.has_errors(allow_planned=True) is False
    assert main(["--root", str(tmp_path), "--allow-planned"]) == 0
    assert main(["--root", str(tmp_path)]) == 1


def test_detects_duplicates_and_broken_depends(tmp_path: Path) -> None:
    """Duplicate paths and unknown depends_on targets fail validation."""
    entries = _base_entries()
    entries.append(
        {
            "path": "packages/contracts/a.py",
            "layer": "contracts",
            "kind": "source",
            "batch": "B01",
            "status": "written",
            "depends_on": ["packages/missing.py"],
        }
    )
    manifest_path = _write_repo(tmp_path, entries)
    report = validate_manifest(tmp_path, manifest_path)
    assert report.duplicate_paths == ["packages/contracts/a.py"]
    assert report.broken_depends == [
        "packages/contracts/a.py -> missing dep packages/missing.py"
    ]
    assert report.has_errors(allow_planned=True) is True


def test_detects_dependency_cycles_and_layer_violations(tmp_path: Path) -> None:
    """Cycles and upward/forbidden layer edges fail even with --allow-planned."""
    entries = [
        _e("docs/plan/manifest.json", "docs", k="config_doc_asset"),
        _e("packages/contracts/a.py", "contracts", ["packages/db/b.py"]),
        _e("packages/db/b.py", "db", ["packages/contracts/a.py"], b="B02"),
        _e("apps/api/route.py", "api", ["packages/agent_core/loop.py"], b="B02"),
        _e("packages/agent_core/loop.py", "agent_core", b="B02"),
    ]
    manifest_path = _write_repo(tmp_path, entries)
    report = validate_manifest(tmp_path, manifest_path)
    assert len(report.cycles) == 1
    assert len(report.layer_violations) == 2
    assert main(["--root", str(tmp_path), "--allow-planned"]) == 1


def test_extra_files_and_ignored_paths(tmp_path: Path) -> None:
    """Un-manifested repo files fail while cache, venv, lock, and env files pass."""
    entries = _base_entries()
    manifest_path = _write_repo(tmp_path, entries)
    for ignored in [
        ".git/HEAD",
        ".venv/bin/python",
        "node_modules/pkg/index.js",
        "__pycache__/x.pyc",
        ".mypy_cache/state.json",
        "pnpm-lock.yaml",
        "uv.lock",
        ".env",
        ".coverage",
        "apps/web/tsconfig.tsbuildinfo",
    ]:
        p = tmp_path / ignored
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("ignored\n", encoding="utf-8")

    clean_report = validate_manifest(tmp_path, manifest_path)
    assert clean_report.extra_repo_files == []

    (tmp_path / "untracked.py").write_text("x = 1\n", encoding="utf-8")
    dirty_report = validate_manifest(tmp_path, manifest_path)
    assert dirty_report.extra_repo_files == ["untracked.py"]


def test_update_progress_refreshes_totals_and_batch_rows(tmp_path: Path) -> None:
    """--update-progress recomputes PROGRESS.md header and batch counts from disk."""
    entries = _base_entries()
    entries.extend(
        [
            {
                "path": "docs/plan/PROGRESS.md",
                "layer": "docs",
                "kind": "config_doc_asset",
                "batch": "B01",
                "status": "written",
                "depends_on": [],
            },
            {
                "path": "packages/api/pending.py",
                "layer": "api",
                "kind": "source",
                "batch": "B02",
                "status": "planned",
                "depends_on": [],
            },
        ]
    )
    progress_md = tmp_path / "docs" / "plan" / "PROGRESS.md"
    progress_md.parent.mkdir(parents=True, exist_ok=True)
    progress_md.write_text(
        "# PROGRESS\n\n"
        "- **Total Tracked Files**: 0 "
        "(`written`: 0, `planned`: 0, `tested`: 0, `reviewed`: 0)\n\n"
        "| Batch | Scope | Total | Planned | Written | Tested | Reviewed | Status |\n"
        "|---|---|---:|---:|---:|---:|---:|---|\n"
        "| `B01` | Contracts | 0 | 0 | 0 | 0 | 0 | planned |\n"
        "| `B02` | Config | 0 | 0 | 0 | 0 | 0 | planned |\n",
        encoding="utf-8",
    )
    _write_repo(
        tmp_path,
        entries,
        disk_files=[
            "docs/plan/PROGRESS.md",
            "packages/contracts/a.py",
            "packages/db/b.py",
        ],
    )
    rc = main(["--root", str(tmp_path), "--allow-planned", "--update-progress"])
    assert rc == 0
    text = progress_md.read_text(encoding="utf-8")
    assert "5 (`written`: 4, `planned`: 1, `tested`: 0, `reviewed`: 0)" in text
    assert "| `B01` | Contracts | 3 | 0 | 3 | 0 | 0 | complete |" in text
    assert "| `B02` | Config | 2 | 1 | 1 | 0 | 0 | in_progress |" in text


def test_tri_manifest_ext_ext2_layers_and_three_digit_batches(tmp_path: Path) -> None:
    """Combined manifest-ext/ext2 enforce layer rules and B100-B683 PROGRESS rows."""
    mpath = _write_repo(tmp_path, _base_entries())
    ext_file = mpath.with_name("manifest-ext.json")
    ext2_file = mpath.with_name("manifest-ext2.json")
    ext = [
        _e("docs/plan/manifest-ext.json", "docs", b="B100", k="config_doc_asset"),
        _e("docs/plan/PROGRESS.md", "docs", b="B100", k="config_doc_asset"),
        _e("packages/connectors/c.py", "connectors", b="B100"),
        _e("packages/tools/t.py", "tools", ["packages/connectors/c.py"], b="B100"),
        _e("packages/ui/u.ts", "ui", ["packages/contracts/a.py"], b="B100"),
        _e("packages/agent_core/a.py", "agent_core", b="B100"),
    ]
    ext2 = [
        _e("docs/plan/manifest-ext2.json", "docs", b="B466", k="config_doc_asset"),
        _e("packages/thai/th.py", "thai", ["packages/db/b.py"], b="B683"),
        _e(
            "packages/connectors_ext/ce.py",
            "connectors_ext",
            ["packages/tools/t.py"],
            b="B683",
        ),
        _e(
            "packages/channels/ch.py",
            "channels",
            ["packages/agent_core/a.py"],
            b="B683",
        ),
        _e("packages/contracts/a.py", "contracts", b="B683"),
    ]
    ext_file.write_text(json.dumps({"files": ext}), encoding="utf-8")
    ext2_file.write_text(json.dumps({"files": ext2}), encoding="utf-8")
    disk = (
        "packages/connectors/c.py",
        "packages/tools/t.py",
        "packages/ui/u.ts",
        "packages/agent_core/a.py",
        "packages/thai/th.py",
        "packages/connectors_ext/ce.py",
        "packages/channels/ch.py",
    )
    for p in disk:
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text("# ext\n", encoding="utf-8")
    prog = tmp_path / "docs" / "plan" / "PROGRESS.md"
    hdr = (
        "- **Total Tracked Files**: 0 (`written`: 0, `planned`: 0, "
        "`tested`: 0, `reviewed`: 0)"
    )
    prog.write_text(
        f"{hdr}\n| `B100` | UI | 0 | 0 | 0 | 0 | 0 | planned |\n"
        f"| `B466` | Plan | 0 | 0 | 0 | 0 | 0 | planned |\n"
        f"| `B683` | Cost | 0 | 0 | 0 | 0 | 0 | planned |\n",
        encoding="utf-8",
    )
    rep = validate_manifest(tmp_path, mpath)
    assert rep.duplicate_paths == ["packages/contracts/a.py"]
    assert len(rep.layer_violations) == 5
    ext[3]["depends_on"] = ext[4]["depends_on"] = []
    ext2.pop()
    for row in ext2[1:]:
        row["depends_on"] = ["packages/contracts/a.py"]
    ext_file.write_text(json.dumps({"files": ext}), encoding="utf-8")
    ext2_file.write_text(json.dumps({"files": ext2}), encoding="utf-8")
    assert main(["--root", str(tmp_path), "--allow-planned", "--update-progress"]) == 0
    out = prog.read_text("utf-8")
    assert "| `B100` | UI | 6 | 0 | 6 | 0 | 0 | complete |" in out
    assert "| `B466` | Plan | 1 | 0 | 1 | 0 | 0 | complete |" in out
    assert "| `B683` | Cost | 3 | 0 | 3 | 0 | 0 | complete |" in out
