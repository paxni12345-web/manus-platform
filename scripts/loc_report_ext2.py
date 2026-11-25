"""Report actual LOC per ext2 pack compared against planned estimates.

Callers: Developer CLI, release readiness checks, and unit tests.
Constraints: Pure Python stdlib + scripts.loc_report; <= 180 LOC.
             NEVER statically imports evals or apps.web.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from scripts.loc_report import count_lines


@dataclass(frozen=True, slots=True)
class PackLocComparison:
    """Actual vs estimated LOC metrics for one ext2 pack or batch."""

    pack: str
    file_count: int
    actual_loc: int
    estimated_loc: int
    delta: int


def _load_ext2_pack_files(manifest_path: Path) -> dict[str, list[str]]:
    if not manifest_path.is_file():
        return {}
    raw: Any = json.loads(manifest_path.read_text(encoding="utf-8"))
    items = raw.get("files", []) if isinstance(raw, dict) else raw
    grouped: dict[str, list[str]] = defaultdict(list)
    for item in items:
        if not isinstance(item, dict) or "path" not in item:
            continue
        pack = str(item.get("pack") or item.get("batch") or "unassigned")
        grouped[pack].append(str(item["path"]))
    return dict(grouped)


def compare_pack_loc(
    root: Path,
    *,
    manifest_path: Path,
    estimates: Mapping[str, int] | None = None,
) -> list[PackLocComparison]:
    """Count actual LOC per pack on disk and compare with estimated LOC."""
    pack_files = _load_ext2_pack_files(manifest_path)
    est_map = estimates or {}
    all_packs = sorted(set(pack_files) | set(est_map))
    results: list[PackLocComparison] = []
    for pack in all_packs:
        paths = pack_files.get(pack, [])
        actual = sum(count_lines(root / rel) for rel in paths if (root / rel).is_file())
        estimated = int(est_map.get(pack, actual))
        results.append(
            PackLocComparison(
                pack=pack,
                file_count=len(paths),
                actual_loc=actual,
                estimated_loc=estimated,
                delta=actual - estimated,
            )
        )
    return results


def adjust_estimates(
    comparisons: Sequence[PackLocComparison],
) -> dict[str, int]:
    """Return updated pack -> actual_loc mapping for calibrating plan estimates."""
    return {c.pack: c.actual_loc for c in comparisons}


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for scripts/loc_report_ext2.py."""
    parser = argparse.ArgumentParser(description="Compare ext2 pack LOC vs estimates")
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parent.parent
    )
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--estimates", type=Path, default=None)
    parser.add_argument("--write-adjusted", type=Path, default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = args.root.resolve()
    mpath = args.manifest or (root / "docs" / "plan" / "manifest-ext2.json")
    est: dict[str, int] = {}
    if args.estimates and args.estimates.is_file():
        raw_est = json.loads(args.estimates.read_text(encoding="utf-8"))
        if isinstance(raw_est, dict):
            est = {str(k): int(v) for k, v in raw_est.items()}

    rows = compare_pack_loc(root, manifest_path=mpath, estimates=est)
    if args.write_adjusted:
        args.write_adjusted.write_text(
            json.dumps(adjust_estimates(rows), indent=2) + "\n", encoding="utf-8"
        )

    if args.as_json:
        print(json.dumps([asdict(r) for r in rows], indent=2))
    else:
        print("Pack                 Files   Actual  Estimated    Delta")
        print("-------------------------------------------------------")
        for r in rows:
            print(
                f"{r.pack:<20} {r.file_count:>5} {r.actual_loc:>8} "
                f"{r.estimated_loc:>10} {r.delta:>+8}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
