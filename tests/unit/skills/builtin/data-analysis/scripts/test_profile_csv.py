"""Unit tests for packages/skills/builtin/data-analysis/scripts/profile_csv.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any


def _load_profile_csv() -> Any:
    script = Path("packages/skills/builtin/data-analysis/scripts/profile_csv.py")
    spec = importlib.util.spec_from_file_location("profile_csv", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.profile_csv


def test_profile_csv_counts_rows_nulls_duplicates_and_types(tmp_path: Path) -> None:
    profile_csv = _load_profile_csv()
    csv_path = tmp_path / "sales.csv"
    csv_path.write_text(
        "region,units,revenue\nBKK,10,1250.5\nBKK,10,1250.5\nCNX,,800.0\n",
        encoding="utf-8",
    )
    report = profile_csv(csv_path)
    assert report["row_count"] == 3
    assert report["duplicate_rows"] == 1
    cols = {c["name"]: c for c in report["columns"]}
    assert cols["region"]["type"] == "str"
    assert cols["units"]["type"] == "int"
    assert cols["units"]["null_count"] == 1
    assert cols["revenue"]["type"] == "float"
