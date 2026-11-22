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
    "contracts root docs ui|config contracts-ts|"
    "security db observability infra thai|sandbox llm docgen|"
    "orgs connectors memory billing|"
    "notifications platform scheduler tools connectors_ext channels|"
    "skills context scripts|agent_core web|"
    "api worker cli evals web-e2e|eval-tasks tests"
)
LAYER_RANK: dict[str, int] = {
    name: rank for rank, grp in enumerate(_LAYERS.split("|")) for name in grp.split()
}
FORBIDDEN_DEPS: dict[str, frozenset[str]] = {
    "contracts": frozenset(k for k in LAYER_RANK if k != "contracts"),
    "ui": frozenset(k for k in LAYER_RANK if k != "ui"),
    "api": frozenset("agent_core tools llm context sandbox".split()),
    "tools": frozenset("agent_core api worker cli connectors memory scheduler".split()),
    "security": frozenset({"db"}),
    "llm": frozenset({"db"}),
    "context": frozenset("agent_core api worker cli".split()),
    "thai": frozenset("db agent_core api worker cli tools connectors channels".split()),
    "connectors_ext": frozenset("agent_core tools db api worker cli".split()),
    "channels": frozenset("agent_core tools llm sandbox".split()),
}
_BATCH_ROW_RE = re.compile(
    r"^(\|\s*`(B\d{2,3})`\s*\|\s*[^|]+\|\s*)\d+(\s*\|\s*)\d+(\s*\|\s*)\d+"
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
        structural = bool(
            self.duplicate_paths
            or self.broken_depends
            or self.cycles
            or self.layer_violations
            or self.extra_repo_files
        )
        return structural if allow_planned else (structural or bool(self.missing_files))


def _lazy_runtime_info() -> tuple[str, bool]:
    try:
        importlib.import_module("packages.config")
    except ImportError:
        return CONTRACT_VERSION, False
    return CONTRACT_VERSION, True


def _skip_dir(d: str) -> bool:
    return (
        d in IGNORED_DIRS or d.endswith(".egg-info") or (d[:1] == "." and "cache" in d)
    )


def _skip_file(f: str) -> bool:
    return f in IGNORED_FILES or f[:10] == ".coverage." or f.endswith(IGNORED_SUFFIXES)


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
    """Load manifest.json and optional sibling manifest-ext/ext2 JSON entries."""
    names = (manifest_path.name, "manifest-ext.json", "manifest-ext2.json")
    paths = [
        p
        for n in names
        if (p := manifest_path.with_name(n)) == manifest_path or p.is_file()
    ]
    items: list[dict[str, Any]] = [
        x
        for r in (json.loads(p.read_text("utf-8")) for p in paths)
        for x in (r["files"] if isinstance(r, dict) else r)
    ]
    return [
        ManifestEntry(
            str(x["path"]),
            str(x.get("layer", "root")),
            str(x.get("kind", "source")),
            str(x.get("batch", "")),
            str(x.get("status", "planned")),
            tuple(str(d) for d in x.get("depends_on", [])),
        )
        for x in items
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
                violations.append(
                    f"{entry.path} ({entry.layer}) -> {dep_path} ({dep.layer})"
                )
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
    empty = dict.fromkeys(("total", "written", "planned", "tested", "reviewed"), 0)
    stats: dict[str, dict[str, int]] = defaultdict(empty.copy)
    totals = empty.copy()
    for e in entries:
        on_disk = (root / e.path).is_file()
        for bucket in (totals, stats[e.batch]):
            bucket["total"] += 1
            bucket["written" if on_disk else "planned"] += 1
            bucket["tested"] += int(on_disk and e.status in {"tested", "reviewed"})
            bucket["reviewed"] += int(on_disk and e.status == "reviewed")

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
            st = "in_progress" if s["written"] > 0 else "planned"
            if s["planned"] == 0 and s["total"] > 0:
                st = "complete"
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
    for flag in ("--manifest", "--progress"):
        p.add_argument(flag, type=Path, default=None)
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
    for tag, vals in (
        ("DUP", rep.duplicate_paths),
        ("BROKEN", rep.broken_depends),
        ("CYCLE", [" -> ".join(x) for x in rep.cycles]),
        ("LAYER", rep.layer_violations),
        ("EXTRA", rep.extra_repo_files),
    ):
        for err in vals:
            print(f"{tag}: {err}", file=sys.stderr)
    return 1 if rep.has_errors(allow_planned=args.allow_planned) else 0


if __name__ == "__main__":
    raise SystemExit(main())
