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

from packages.contracts.version import CONTRACT_VERSION

IGNORED_DIRS = frozenset(
    ".git .venv node_modules dist .next __pycache__ htmlcov .turbo".split()
)
IGNORED_FILES = frozenset("pnpm-lock.yaml uv.lock .env .coverage .DS_Store".split())
IGNORED_SUFFIXES = (".pyc", ".pyo", ".tsbuildinfo")
_LAYERS = (
    "contracts root docs ui sdks|config contracts-ts|"
    "security db observability infra thai|sandbox llm docgen|"
    "orgs connectors memory billing enterprise support_tools mlops|"
    "notifications platform scheduler tools connectors_ext channels "
    "realtime gui_agent marketplace partners|skills context scripts|"
    "agent_core web admin mobile|api worker cli evals web-e2e|eval-tasks tests"
)
LAYER_RANK: dict[str, int] = {
    n: r for r, grp in enumerate(_LAYERS.split("|")) for n in grp.split()
}
_FORB = (
    "api:agent_core tools llm context sandbox gui_agent|"
    "tools:agent_core api worker cli connectors memory scheduler|"
    "security:db|llm:db|context:agent_core api worker cli|"
    "thai:db agent_core api worker cli tools connectors channels|"
    "connectors_ext:agent_core tools db api worker cli|"
    "channels:agent_core tools llm sandbox|realtime:agent_core tools llm sandbox|"
    "gui_agent:agent_core api worker cli|mlops:db agent_core api worker cli|"
    "enterprise:agent_core tools api worker cli"
)
FORBIDDEN_DEPS: dict[str, frozenset[str]] = {
    **{k: frozenset(v.split()) for k, v in (r.split(":") for r in _FORB.split("|"))},
    **{k: frozenset(LAYER_RANK) - {k} for k in ("contracts", "ui", "sdks")},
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
        bad = bool(
            self.duplicate_paths
            or self.broken_depends
            or self.cycles
            or self.layer_violations
            or self.extra_repo_files
        )
        return bad if allow_planned else (bad or bool(self.missing_files))


def _lazy_runtime_info() -> tuple[str, bool]:
    try:
        importlib.import_module("packages.config")
    except ImportError:
        return CONTRACT_VERSION, False
    return CONTRACT_VERSION, True


def _skip_dir(d: str) -> bool:
    return d in IGNORED_DIRS or d.endswith(".egg-info") or d[:1] == "." and "cache" in d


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
    items = [
        x
        for n in (manifest_path.name, "manifest-ext.json", "manifest-ext2.json")
        if (p := manifest_path.with_name(n)) == manifest_path or p.is_file()
        for r in (json.loads(p.read_text("utf-8")),)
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


def _find_cycles(g: dict[str, tuple[str, ...]]) -> list[list[str]]:
    st: dict[str, int] = {}
    stk: list[str] = []
    cyc: list[list[str]] = []

    def dfs(u: str) -> None:
        st[u] = 1
        stk.append(u)
        for v in g.get(u, ()):
            if v in g and (sv := st.get(v, 0)) != 2:
                cyc.append([*stk[stk.index(v) :], v]) if sv == 1 else dfs(v)
        stk.pop()
        st[u] = 2

    for node in g:
        if st.get(node, 0) == 0:
            dfs(node)
    return cyc


def _check_layer_violations(
    entries: Sequence[ManifestEntry], by_path: dict[str, ManifestEntry]
) -> list[str]:
    bad: list[str] = []
    for entry in entries:
        if entry.kind != "source" or (sr := LAYER_RANK.get(entry.layer)) is None:
            continue
        forb = FORBIDDEN_DEPS.get(entry.layer, frozenset())
        ts = entry.path.startswith("packages/sandbox/toolserver/")
        for dp in entry.depends_on:
            if (dep := by_path.get(dp)) is None:
                continue
            dr = LAYER_RANK.get(dep.layer) or 0
            ts_bad = ts and (dep.layer == "db" or dp == "packages/config/secrets.py")
            if dep.layer == "tests" or dep.kind == "test":
                bad.append(f"{entry.path} ({entry.layer}) -> test {dp}")
            elif dep.layer in forb or ts_bad or dr > sr:
                bad.append(f"{entry.path} ({entry.layer}) -> {dp} ({dep.layer})")
    return bad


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
    return ManifestReport(
        dups,
        broken,
        cycles,
        layer_err,
        extra,
        missing,
        len(entries) - len(missing),
        len(missing),
        len(entries),
    )


def update_progress_markdown(
    progress_path: Path, entries: Sequence[ManifestEntry], root: Path
) -> str:
    """Recompute batch & overall counts in PROGRESS.md from disk + manifest."""
    empty = dict.fromkeys(("total", "written", "planned", "tested", "reviewed"), 0)
    stats: dict[str, dict[str, int]] = defaultdict(empty.copy)
    totals = empty.copy()
    for entry in entries:
        on_disk = (root / entry.path).is_file()
        for bucket in (totals, stats[entry.batch]):
            bucket["total"] += 1
            bucket["written" if on_disk else "planned"] += 1
            bucket["tested"] += int(on_disk and entry.status in {"tested", "reviewed"})
            bucket["reviewed"] += int(on_disk and entry.status == "reviewed")

    t = totals
    lines: list[str] = []
    for line in progress_path.read_text(encoding="utf-8").splitlines():
        if tm := _TOTAL_LINE_RE.match(line):
            line = (
                f"{tm.group(1)}{t['total']} (`written`: {t['written']}, "
                f"`planned`: {t['planned']}, `tested`: {t['tested']}, "
                f"`reviewed`: {t['reviewed']})"
            )
        elif (rm := _BATCH_ROW_RE.match(line)) and rm.group(2) in stats:
            s, g = stats[rm.group(2)], rm.groups()
            st = (
                "complete"
                if s["planned"] == 0 and s["total"] > 0
                else ("in_progress" if s["written"] > 0 else "planned")
            )
            line = (
                f"{g[0]}{s['total']}{g[2]}{s['planned']}{g[3]}{s['written']}"
                f"{g[4]}{s['tested']}{g[5]}{s['reviewed']}{g[6]}{st}{g[7]}"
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
    errs = (
        ("DUP", rep.duplicate_paths),
        ("BROKEN", rep.broken_depends),
        ("CYCLE", [" -> ".join(x) for x in rep.cycles]),
        ("LAYER", rep.layer_violations),
        ("EXTRA", rep.extra_repo_files),
    )
    for tag, vals in errs:
        for err in vals:
            print(f"{tag}: {err}", file=sys.stderr)
    return 1 if rep.has_errors(allow_planned=args.allow_planned) else 0


if __name__ == "__main__":
    raise SystemExit(main())
