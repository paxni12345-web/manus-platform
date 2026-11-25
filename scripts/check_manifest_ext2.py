"""Validate docs/plan/manifest-ext2.json against base/ext1 manifests and disk.

Callers: CI contract checks, developer CLI, and unit tests.
Constraints: Pure Python stdlib + scripts.check_manifest; <= 220 LOC.
             NEVER statically imports evals or apps.web.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.check_manifest import ManifestEntry, validate_manifest


@dataclass(frozen=True, slots=True)
class Ext2ManifestReport:
    """Validation summary for docs/plan/manifest-ext2.json."""

    total_ext2: int
    duplicate_paths: list[str]
    collisions_with_base: list[str]
    collisions_with_ext1: list[str]
    missing_tests: list[str]
    dag_errors: list[str]

    def has_errors(self, *, allow_planned: bool = False) -> bool:
        """Return True if any blocking ext2 manifest violation was found."""
        structural = bool(
            self.duplicate_paths
            or self.collisions_with_base
            or self.collisions_with_ext1
            or self.dag_errors
        )
        return structural if allow_planned else (structural or bool(self.missing_tests))


def _load_entries(path: Path) -> list[ManifestEntry]:
    if not path.is_file():
        return []
    raw: Any = json.loads(path.read_text(encoding="utf-8"))
    items = raw.get("files", []) if isinstance(raw, dict) else raw
    return [
        ManifestEntry(
            path=str(x["path"]),
            layer=str(x.get("layer", "root")),
            kind=str(x.get("kind", "source")),
            batch=str(x.get("batch", "")),
            status=str(x.get("status", "planned")),
            depends_on=tuple(str(d) for d in x.get("depends_on", [])),
        )
        for x in items
        if isinstance(x, dict) and "path" in x
    ]


def _expected_test_candidates(src_path: str) -> tuple[str, ...]:
    p = Path(src_path)
    stem = p.stem
    if src_path.startswith("scripts/"):
        return (f"tests/unit/scripts/test_{stem}.py",)
    if src_path.startswith("packages/"):
        parts = p.parts
        pkg = parts[1] if len(parts) > 1 else "misc"
        return (
            f"tests/unit/{pkg}/test_{stem}.py",
            f"tests/unit/test_{stem}.py",
            f"tests/integration/test_{stem}.py",
        )
    return ()


def validate_manifest_ext2(
    root: Path,
    *,
    manifest_ext2_path: Path | None = None,
    require_tests: bool = False,
) -> Ext2ManifestReport:
    """Check ext2 manifest for duplicates, base/ext1 collisions, DAG, and tests."""
    plan_dir = root / "docs" / "plan"
    ext2_path = manifest_ext2_path or (plan_dir / "manifest-ext2.json")
    base_path = plan_dir / "manifest.json"
    ext1_path = plan_dir / "manifest-ext.json"

    ext2_entries = _load_entries(ext2_path)
    base_paths = {e.path for e in _load_entries(base_path)}
    ext1_paths = {e.path for e in _load_entries(ext1_path)}

    dups = sorted(p for p, c in Counter(e.path for e in ext2_entries).items() if c > 1)
    base_cols = sorted(e.path for e in ext2_entries if e.path in base_paths)
    ext1_cols = sorted(e.path for e in ext2_entries if e.path in ext1_paths)

    all_paths = base_paths | ext1_paths | {e.path for e in ext2_entries}
    missing_tests: list[str] = []
    if require_tests:
        for entry in ext2_entries:
            if entry.kind != "source":
                continue
            candidates = _expected_test_candidates(entry.path)
            if candidates and not any(
                c in all_paths or (root / c).is_file() for c in candidates
            ):
                missing_tests.append(entry.path)

    dag_errors: list[str] = []
    if base_path.is_file():
        rep = validate_manifest(root, base_path)
        dag_errors.extend(f"BROKEN: {x}" for x in rep.broken_depends)
        dag_errors.extend(f"CYCLE: {' -> '.join(x)}" for x in rep.cycles)
        dag_errors.extend(f"LAYER: {x}" for x in rep.layer_violations)

    return Ext2ManifestReport(
        total_ext2=len(ext2_entries),
        duplicate_paths=dups,
        collisions_with_base=base_cols,
        collisions_with_ext1=ext1_cols,
        missing_tests=sorted(missing_tests),
        dag_errors=dag_errors,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for scripts/check_manifest_ext2.py."""
    parser = argparse.ArgumentParser(description="Validate manifest-ext2.json")
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parent.parent
    )
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--allow-planned", action="store_true")
    parser.add_argument("--require-tests", action="store_true")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(list(argv) if argv is not None else None)

    rep = validate_manifest_ext2(
        args.root.resolve(),
        manifest_ext2_path=args.manifest,
        require_tests=args.require_tests,
    )
    if args.as_json:
        print(
            json.dumps(
                {
                    "total_ext2": rep.total_ext2,
                    "duplicate_paths": rep.duplicate_paths,
                    "collisions_with_base": rep.collisions_with_base,
                    "collisions_with_ext1": rep.collisions_with_ext1,
                    "missing_tests": rep.missing_tests,
                    "dag_errors": rep.dag_errors,
                },
                indent=2,
            )
        )
    else:
        print(
            f"Ext2 Manifest: total={rep.total_ext2} dups={len(rep.duplicate_paths)} "
            f"base_col={len(rep.collisions_with_base)} "
            f"ext1_col={len(rep.collisions_with_ext1)} "
            f"dag_err={len(rep.dag_errors)}"
        )
        for err in (
            rep.duplicate_paths
            + rep.collisions_with_base
            + rep.collisions_with_ext1
            + rep.dag_errors
        ):
            print(err, file=sys.stderr)
    return 1 if rep.has_errors(allow_planned=args.allow_planned) else 0


if __name__ == "__main__":
    raise SystemExit(main())
