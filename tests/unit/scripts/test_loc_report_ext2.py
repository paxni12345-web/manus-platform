"""Unit tests for scripts/loc_report_ext2.py.

Target: scripts/loc_report_ext2.py.
Constraints: Pure offline tests using tmp_path; <= 120 LOC.
"""

from __future__ import annotations

import json
from pathlib import Path

from scripts.loc_report_ext2 import adjust_estimates, compare_pack_loc, main


def test_compare_pack_loc_and_adjust_estimates(tmp_path: Path) -> None:
    """compare_pack_loc computes actual vs estimated deltas and calibrates estimates."""
    src_a = tmp_path / "packages" / "connectors_ext" / "a.py"
    src_b = tmp_path / "packages" / "channels" / "b.py"
    src_a.parent.mkdir(parents=True, exist_ok=True)
    src_b.parent.mkdir(parents=True, exist_ok=True)
    src_a.write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
    src_b.write_text("x = 10\ny = 20\n", encoding="utf-8")

    manifest = tmp_path / "manifest-ext2.json"
    manifest.write_text(
        json.dumps(
            {
                "files": [
                    {"path": "packages/connectors_ext/a.py", "pack": "E17"},
                    {"path": "packages/channels/b.py", "pack": "E25"},
                ]
            }
        ),
        encoding="utf-8",
    )

    rows = compare_pack_loc(
        tmp_path,
        manifest_path=manifest,
        estimates={"E17": 5, "E25": 1},
    )
    by_pack = {r.pack: r for r in rows}
    assert by_pack["E17"].actual_loc == 3
    assert by_pack["E17"].delta == -2
    assert by_pack["E25"].actual_loc == 2
    assert by_pack["E25"].delta == 1

    adjusted = adjust_estimates(rows)
    assert adjusted == {"E17": 3, "E25": 2}


def test_cli_writes_adjusted_estimates(tmp_path: Path) -> None:
    """CLI --write-adjusted emits calibrated pack estimates JSON."""
    f = tmp_path / "packages" / "llm" / "m.py"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("one = 1\ntwo = 2\n", encoding="utf-8")

    manifest = tmp_path / "manifest-ext2.json"
    manifest.write_text(
        json.dumps({"files": [{"path": "packages/llm/m.py", "pack": "E28"}]}),
        encoding="utf-8",
    )
    est_file = tmp_path / "estimates.json"
    est_file.write_text(json.dumps({"E28": 10}), encoding="utf-8")
    out_file = tmp_path / "adjusted.json"

    rc = main(
        [
            "--root",
            str(tmp_path),
            "--manifest",
            str(manifest),
            "--estimates",
            str(est_file),
            "--write-adjusted",
            str(out_file),
            "--json",
        ]
    )
    assert rc == 0
    assert json.loads(out_file.read_text(encoding="utf-8")) == {"E28": 2}
