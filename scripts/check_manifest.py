"""Validate docs/plan/manifest.json DAG, layer rules, disk sync, and PROGRESS.md.

Callers: Makefile (`make manifest`), CI workflow, pre-commit hook, and unit tests.
Constraints: Stdlib + contracts (optional config); stays <= 300 LOC cleanly.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packages.contracts.version import CONTRACT_VERSION

IGNORED_DIRS = frozenset(
    ".git .venv node_modules dist .next __pycache__ htmlcov .turbo".split()
)
IGNORED_FILES = frozenset("pnpm-lock.yaml uv.lock .env .coverage .DS_Store".split())
IGNORED_SUFFIXES = (".pyc", ".pyo", ".tsbuildinfo")
_LAYERS = (
    "contracts root docs|config contracts-ts|security db observability infra|"
    "sandbox llm|tools context scripts|agent_core web|"
    "api worker cli evals web-e2e|eval-tasks tests"
)
LAYER_RANK: dict[str, int] = {
    name: rank for rank, grp in enumerate(_LAYERS.split("|")) for name in grp.split()
}
FORBIDDEN_DEPS: dict[str, frozenset[str]] = {
    "contracts": frozenset(k for k in LAYER_RANK if k != "contracts"),
    "api": frozenset({"agent_core", "tools", "llm", "context", "sandbox"}),
    "tools": frozenset({"agent_core", "api", "worker", "cli"}),
    "security": frozenset({"db"}),
    "llm": frozenset({"db"}),
    "context": frozenset({"agent_core", "api", "worker", "cli"}),
}
_BATCH_ROW_RE = re.compile(
    r"^(\|\s*`(B\d{2})`\s*\|\s*[^|]+\|\s*)\d+(\s*\|\s*)\d+(\s*\|\s*)\d+"
    r"(\s*\|\s*)\d+(\s*\|\s*)\d+(\s*\|\s*)\S+(?:\s*\([^)]+\))?(\s*\|\s*)$"
)
_TOTAL_LINE_RE = re.compile(
    r"^(- \*\*Total Tracked Files\*\*:\s*)\d+\s*\(`written`:\s*\d+,\s*"
    r"`planned`:\s*\d+,\s*`tested`:\s*\d+,\s*`reviewed`:\s*\d+\)\s*$"
)


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    """Normalized file entry parsed from docs/plan/manifest.json."""

    path: str
    layer: str
    kind: str
    batch: str
    status: str
    depends_on: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ManifestReport:
    """Validation results returned by validate_manifest."""

    duplicate_paths: list[str]
    broken_depends: list[str]
    cycles: list[list[str]]
    layer_violations: list[str]
    extra_repo_files: list[str]
    missing_files: list[str]
    written_count: int
    planned_count: int
    total_count: int

    def has_errors(self, *, allow_planned: bool = False) -> bool:
        """Return True if any blocking validation issue was detected."""
        structural = any(
            (
                self.duplicate_paths,
                self.broken_depends,
                self.cycles,
                self.layer_violations,
                self.extra_repo_files,
            )
        )
        return structural if allow_planned else (structural or bool(self.missing_files))


def _lazy_runtime_info() -> tuple[str, bool]:
    try:
        importlib.import_module("packages.config")
    except ImportError:
        return CONTRACT_VERSION, False
    return CONTRACT_VERSION, True


def _skip_dir(name: str) -> bool:
    return (
        name in IGNORED_DIRS
        or name.endswith(".egg-info")
        or (name.startswith(".") and "cache" in name)
    )


def _skip_file(name: str) -> bool:
    return (
        name in IGNORED_FILES
        or name.startswith(".coverage.")
        or name.endswith(IGNORED_SUFFIXES)
    )


def scan_repo_files(root: Path) -> set[str]:
    """Return POSIX paths of all non-ignored files beneath root."""
    discovered: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not _skip_dir(d))
        rel_dir = Path(dirpath).relative_to(root)
        prefix = "" if rel_dir == Path(".") else f"{rel_dir.as_posix()}/"
        discovered.update(f"{prefix}{f}" for f in filenames if not _skip_file(f))
    return discovered


def load_manifest_entries(manifest_path: Path) -> list[ManifestEntry]:
    """Load and parse file entries from manifest.json."""
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = raw["files"] if isinstance(raw, dict) else raw
    return [
        ManifestEntry(
            str(item["path"]),
            str(item.get("layer", "root")),
            str(item.get("kind", "source")),
            str(item.get("batch", "")),
            str(item.get("status", "planned")),
            tuple(str(d) for d in item.get("depends_on", [])),
        )
        for item in items
    ]


def _find_cycles(graph: dict[str, tuple[str, ...]]) -> list[list[str]]:
    state: dict[str, int] = {}
    stack: list[str] = []
    cycles: list[list[str]] = []

    def dfs(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for dep in graph.get(node, ()):
            if dep in graph and (st := state.get(dep, 0)) != 2:
                if st == 1:
                    cycles.append([*stack[stack.index(dep) :], dep])
                else:
                    dfs(dep)
        stack.pop()
        state[node] = 2

    for path in graph:
        if state.get(path, 0) == 0:
            dfs(path)
    return cycles


def _check_layer_violations(
    entries: Sequence[ManifestEntry], by_path: dict[str, ManifestEntry]
) -> list[str]:
    violations: list[str] = []
    for entry in entries:
        if entry.kind != "source" or (src_rank := LAYER_RANK.get(entry.layer)) is None:
            continue
        forbidden = FORBIDDEN_DEPS.get(entry.layer, frozenset())
        is_ts = entry.path.startswith("packages/sandbox/toolserver/")
        for dep_path in entry.depends_on:
            if (dep := by_path.get(dep_path)) is None:
                continue
            dst_rank = LAYER_RANK.get(dep.layer) or 0
            ts_bad = is_ts and (
                dep.layer == "db" or dep_path == "packages/config/secrets.py"
            )
            if dep.layer == "tests" or dep.kind == "test":
                violations.append(f"{entry.path} ({entry.layer}) -> test {dep_path}")
            elif dep.layer in forbidden or ts_bad or dst_rank > src_rank:
                msg = f"{entry.path} ({entry.layer}) -> {dep_path} ({dep.layer})"
                violations.append(msg)
    return violations


def validate_manifest(root: Path, manifest_path: Path) -> ManifestReport:
    """Validate manifest graph, layer hierarchy, and disk synchronization."""
    _lazy_runtime_info()
    entries = load_manifest_entries(manifest_path)
    dups = sorted(p for p, c in Counter(e.path for e in entries).items() if c > 1)
    by_path = {e.path: e for e in entries}
    broken = [
        f"{e.path} -> missing dep {d}"
        for e in entries
        for d in e.depends_on
        if d not in by_path
    ]
    cycles = _find_cycles({e.path: e.depends_on for e in entries})
    layer_err = _check_layer_violations(entries, by_path)
    extra = sorted(scan_repo_files(root) - by_path.keys())
    missing = [e.path for e in entries if not (root / e.path).is_file()]
    miss, total = len(missing), len(entries)
    return ManifestReport(
        dups, broken, cycles, layer_err, extra, missing, total - miss, miss, total
    )


def update_progress_markdown(
    progress_path: Path, entries: Sequence[ManifestEntry], root: Path
) -> str:
    """Recompute batch & overall counts in PROGRESS.md from disk + manifest."""
    empty = {"total": 0, "written": 0, "planned": 0, "tested": 0, "reviewed": 0}
    stats: dict[str, dict[str, int]] = defaultdict(lambda: dict(empty))
    totals = dict(empty)
    for e in entries:
        on_disk = (root / e.path).is_file()
        for bucket in (totals, stats[e.batch]):
            bucket["total"] += 1
            bucket["written" if on_disk else "planned"] += 1
            if on_disk and e.status in {"tested", "reviewed"}:
                bucket["tested"] += 1
            if on_disk and e.status == "reviewed":
                bucket["reviewed"] += 1

    lines: list[str] = []
    for line in progress_path.read_text(encoding="utf-8").splitlines():
        if tm := _TOTAL_LINE_RE.match(line):
            line = (
                f"{tm.group(1)}{totals['total']} (`written`: {totals['written']}, "
                f"`planned`: {totals['planned']}, `tested`: {totals['tested']}, "
                f"`reviewed`: {totals['reviewed']})"
            )
        elif (rm := _BATCH_ROW_RE.match(line)) and rm.group(2) in stats:
            s = stats[rm.group(2)]
            st = (
                "complete"
                if s["planned"] == 0 and s["total"] > 0
                else ("in_progress" if s["written"] > 0 else "planned")
            )
            line = (
                f"{rm.group(1)}{s['total']}{rm.group(3)}{s['planned']}{rm.group(4)}"
                f"{s['written']}{rm.group(5)}{s['tested']}{rm.group(6)}{s['reviewed']}"
                f"{rm.group(7)}{st}{rm.group(8)}"
            )
        lines.append(line)
    out = "\n".join(lines) + "\n"
    progress_path.write_text(out, encoding="utf-8")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for manifest validation and PROGRESS.md sync."""
    p = argparse.ArgumentParser(description="Validate docs/plan/manifest.json")
    for flag in ("--allow-planned", "--update-progress"):
        p.add_argument(flag, action="store_true")
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    p.add_argument("--manifest", type=Path, default=None)
    p.add_argument("--progress", type=Path, default=None)
    args = p.parse_args(argv)

    root: Path = args.root.resolve()
    mpath: Path = args.manifest or (root / "docs" / "plan" / "manifest.json")
    ppath: Path = args.progress or (root / "docs" / "plan" / "PROGRESS.md")
    rep = validate_manifest(root, mpath)
    if args.update_progress and ppath.is_file():
        update_progress_markdown(ppath, load_manifest_entries(mpath), root)

    print(
        f"Manifest: total={rep.total_count} written={rep.written_count} "
        f"planned={rep.planned_count} extra={len(rep.extra_repo_files)} "
        f"dups={len(rep.duplicate_paths)} broken={len(rep.broken_depends)} "
        f"cycles={len(rep.cycles)} layer_err={len(rep.layer_violations)}"
    )
    errs = [
        *(f"DUP: {x}" for x in rep.duplicate_paths),
        *(f"BROKEN: {x}" for x in rep.broken_depends),
        *(f"CYCLE: {' -> '.join(x)}" for x in rep.cycles),
        *(f"LAYER: {x}" for x in rep.layer_violations),
        *(f"EXTRA: {x}" for x in rep.extra_repo_files),
    ]
    for err in errs:
        print(err, file=sys.stderr)
    return 1 if rep.has_errors(allow_planned=args.allow_planned) else 0


if __name__ == "__main__":
    raise SystemExit(main())
