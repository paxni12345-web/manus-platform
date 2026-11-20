"""Scan repository source files and report lines of code against the 300-LOC threshold.

Callers: Makefile (`make manifest`), CI contract stage, and local developer checks.
Constraints: Pure Python stdlib; excludes build/cache/venv dirs;
             supports --max-loc, --strict, --json.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Final

DEFAULT_MAX_LOC: Final[int] = 300
DEFAULT_EXTENSIONS: Final[tuple[str, ...]] = (".py", ".ts", ".tsx")
DEFAULT_EXCLUDED_DIRS: Final[frozenset[str]] = frozenset(
    {
        ".git",
        ".mypy_cache",
        ".next",
        ".pytest_cache",
        ".ruff_cache",
        ".turbo",
        ".venv",
        "__pycache__",
        "build",
        "coverage",
        "data",
        "dist",
        "htmlcov",
        "node_modules",
        "out",
        "venv",
    }
)


@dataclass(frozen=True)
class FileLocEntry:
    """Line-count measurement for a single tracked or discovered source file."""

    path: str
    module: str
    lines: int
    exceeds_limit: bool


@dataclass(frozen=True)
class ModuleLocSummary:
    """Aggregated file and line counts for a logical repository module."""

    module: str
    file_count: int
    total_lines: int
    max_lines: int
    violations_count: int


@dataclass(frozen=True)
class LocReport:
    """Complete LOC scan summary including per-module totals and limit violations."""

    root: str
    max_loc: int
    total_files: int
    total_lines: int
    modules: tuple[ModuleLocSummary, ...]
    violations: tuple[FileLocEntry, ...]
    files: tuple[FileLocEntry, ...]

    def to_dict(self) -> dict[str, Any]:
        """Convert this report into a JSON-serializable dictionary."""
        return {
            "root": self.root,
            "max_loc": self.max_loc,
            "total_files": self.total_files,
            "total_lines": self.total_lines,
            "violations_count": len(self.violations),
            "modules": [asdict(m) for m in self.modules],
            "violations": [asdict(v) for v in self.violations],
            "files": [asdict(f) for f in self.files],
        }


def count_lines(file_path: Path) -> int:
    """Count lines in a text file using UTF-8 decoding with replacement fallback."""
    content = file_path.read_text(encoding="utf-8", errors="replace")
    return len(content.splitlines())


def load_manifest_modules(manifest_path: Path) -> dict[str, str]:
    """Load path-to-module mapping from docs/plan/manifest.json."""
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = raw.get("files", []) if isinstance(raw, dict) else raw
    mapping: dict[str, str] = {}
    for item in entries:
        if isinstance(item, dict) and "path" in item and "module" in item:
            mapping[str(item["path"])] = str(item["module"])
    return mapping


def infer_module(rel_path: str, manifest_modules: Mapping[str, str]) -> str:
    """Resolve the module name for rel_path from manifest or path prefix."""
    if rel_path in manifest_modules:
        return manifest_modules[rel_path]
    parts = Path(rel_path).parts
    if len(parts) >= 2 and parts[0] in {"packages", "apps"}:
        return parts[1]
    if len(parts) >= 2:
        return parts[0]
    return "root"


def _normalize_extensions(extensions: Sequence[str]) -> tuple[str, ...]:
    normalized: list[str] = []
    for ext in extensions:
        cleaned = ext.strip().lower()
        if not cleaned:
            continue
        if not cleaned.startswith("."):
            cleaned = f".{cleaned}"
        normalized.append(cleaned)
    return tuple(dict.fromkeys(normalized))


def scan_loc(
    root: Path,
    *,
    max_loc: int = DEFAULT_MAX_LOC,
    extensions: Sequence[str] = DEFAULT_EXTENSIONS,
    exclude_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
    manifest_path: Path | None = None,
    manifest_only: bool = False,
) -> LocReport:
    """Scan code files under root and return aggregated LOC and threshold violations."""
    if max_loc < 1:
        raise ValueError(f"max_loc must be >= 1, got {max_loc}")

    resolved_root = root.resolve()
    ext_tuple = _normalize_extensions(extensions)
    manifest_modules: dict[str, str] = {}
    if manifest_path is not None:
        manifest_modules = load_manifest_modules(manifest_path)
    else:
        auto_manifest = resolved_root / "docs" / "plan" / "manifest.json"
        if auto_manifest.is_file():
            try:
                manifest_modules = load_manifest_modules(auto_manifest)
            except json.JSONDecodeError:
                if manifest_only:
                    raise

    entries: list[FileLocEntry] = []
    for dirpath, dirnames, filenames in os.walk(resolved_root):
        dirnames[:] = sorted(d for d in dirnames if d not in exclude_dirs)
        current_dir = Path(dirpath)
        for filename in sorted(filenames):
            if not filename.lower().endswith(ext_tuple):
                continue
            full_path = current_dir / filename
            rel_path = full_path.relative_to(resolved_root).as_posix()
            if manifest_only and rel_path not in manifest_modules:
                continue
            lines = count_lines(full_path)
            module = infer_module(rel_path, manifest_modules)
            entries.append(
                FileLocEntry(
                    path=rel_path,
                    module=module,
                    lines=lines,
                    exceeds_limit=lines > max_loc,
                )
            )

    entries.sort(key=lambda item: item.path)
    grouped: dict[str, list[FileLocEntry]] = defaultdict(list)
    for entry in entries:
        grouped[entry.module].append(entry)

    module_summaries = tuple(
        ModuleLocSummary(
            module=mod,
            file_count=len(mod_entries),
            total_lines=sum(e.lines for e in mod_entries),
            max_lines=max(e.lines for e in mod_entries),
            violations_count=sum(1 for e in mod_entries if e.exceeds_limit),
        )
        for mod, mod_entries in sorted(grouped.items())
    )
    violations = tuple(e for e in entries if e.exceeds_limit)

    return LocReport(
        root=resolved_root.as_posix(),
        max_loc=max_loc,
        total_files=len(entries),
        total_lines=sum(e.lines for e in entries),
        modules=module_summaries,
        violations=violations,
        files=tuple(entries),
    )


def format_text_report(report: LocReport) -> str:
    """Format a LocReport as a readable CLI summary table and violation list."""
    lines = [
        f"LOC Report (root={report.root}, max_loc={report.max_loc})",
        (
            f"Total files: {report.total_files} | "
            f"Total lines: {report.total_lines} | "
            f"Violations: {len(report.violations)}"
        ),
        "",
        "Module                         Files    Lines      Max  Over",
        "------------------------------------------------------------",
    ]
    for mod in report.modules:
        lines.append(
            f"{mod.module:<28} {mod.file_count:>7} {mod.total_lines:>8} "
            f"{mod.max_lines:>8} {mod.violations_count:>5}"
        )
    lines.append("")
    if report.violations:
        lines.append(f"Files exceeding {report.max_loc} LOC:")
        for item in report.violations:
            lines.append(f"  - {item.path}: {item.lines} lines (module={item.module})")
    else:
        lines.append(f"All scanned files are within <= {report.max_loc} LOC.")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for loc_report."""
    parser = argparse.ArgumentParser(
        description="Report per-module LOC and flag source files exceeding --max-loc.",
    )
    parser.add_argument(
        "--root", type=Path, default=Path("."), help="Repository root to scan."
    )
    parser.add_argument(
        "--max-loc",
        type=int,
        default=DEFAULT_MAX_LOC,
        help="Max lines per file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 if any file exceeds limit.",
    )
    parser.add_argument(
        "--json", action="store_true", dest="as_json", help="Emit JSON report."
    )
    parser.add_argument(
        "--manifest", type=Path, default=None, help="Path to manifest.json."
    )
    parser.add_argument(
        "--manifest-only", action="store_true", help="Scan manifest files only."
    )
    parser.add_argument(
        "--ext", action="append", default=None, help="File extension filter."
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for scripts/loc_report.py."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.max_loc < 1:
        parser.error("--max-loc must be >= 1")

    extensions = tuple(args.ext) if args.ext else DEFAULT_EXTENSIONS
    report = scan_loc(
        args.root,
        max_loc=args.max_loc,
        extensions=extensions,
        manifest_path=args.manifest,
        manifest_only=args.manifest_only,
    )
    if args.as_json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(format_text_report(report))

    if args.strict and report.violations:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
