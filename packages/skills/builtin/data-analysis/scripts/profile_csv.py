"""Profile a CSV file's row count, duplicate rows, nulls, and inferred column types.

Callers: Builtin data-analysis skill and unit tests.
Constraints: Pure stdlib csv module; <= 280 LOC; mypy strict.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any


def _infer_type(values: list[str]) -> str:
    non_empty = [v for v in values if v != ""]
    if not non_empty:
        return "empty"
    if all(_is_int(v) for v in non_empty):
        return "int"
    if all(_is_float(v) for v in non_empty):
        return "float"
    return "str"


def _is_int(val: str) -> bool:
    try:
        int(val)
        return True
    except ValueError:
        return False


def _is_float(val: str) -> bool:
    try:
        float(val)
        return True
    except ValueError:
        return False


def profile_csv(csv_path: Path) -> dict[str, Any]:
    """Compute column-level null counts, inferred types, and duplicate row count."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    seen: set[tuple[str, ...]] = set()
    duplicates = 0
    col_values: dict[str, list[str]] = {col: [] for col in fieldnames}

    for row in rows:
        sig = tuple((row.get(col) or "").strip() for col in fieldnames)
        if sig in seen:
            duplicates += 1
        else:
            seen.add(sig)
        for col in fieldnames:
            col_values[col].append((row.get(col) or "").strip())

    columns = [
        {
            "name": col,
            "type": _infer_type(col_values[col]),
            "null_count": sum(1 for v in col_values[col] if v == ""),
        }
        for col in fieldnames
    ]
    return {
        "file": str(csv_path),
        "row_count": len(rows),
        "duplicate_rows": duplicates,
        "columns": columns,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint printing JSON CSV profile."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("Usage: profile_csv.py <data.csv>", file=sys.stderr)
        return 2
    report = profile_csv(Path(args[0]))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
