"""Workspace-confined filesystem operations with atomic writes and search.

Callers: Toolserver files router and unit tests.
Constraints: Strictly rejects path traversal, external symlinks, and oversized reads.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from packages.contracts.sandbox import ResourceLimits


class WorkspacePathError(PermissionError):
    """Raised when a requested path escapes the configured workspace root."""


@dataclass(frozen=True, slots=True)
class ReadSlice:
    """Line-bounded content slice read from a workspace file."""

    path: str
    content: str
    total_lines: int
    truncated: bool


@dataclass(frozen=True, slots=True)
class SearchHit:
    """Single regex/text match inside a workspace file."""

    path: str
    line: int
    text: str


@dataclass(frozen=True, slots=True)
class DirItem:
    """File or subdirectory metadata entry inside workspace."""

    path: str
    is_dir: bool
    size: int


def resolve_workspace_path(workspace_root: Path, raw_path: str) -> Path:
    """Resolve raw_path safely inside workspace_root, rejecting symlink escapes."""
    if "\x00" in raw_path:
        raise WorkspacePathError("Null byte not allowed in path")
    root = workspace_root.resolve(strict=False)
    cleaned = raw_path.strip()
    if cleaned in ("", ".", "/workspace"):
        return root
    rel_text = (
        cleaned.removeprefix("/workspace/")
        if cleaned.startswith("/workspace/")
        else cleaned
    )
    candidate = Path(rel_text)
    if candidate.is_absolute():
        resolved = candidate.resolve(strict=False)
    else:
        resolved = (root / candidate).resolve(strict=False)
    if resolved != root and root not in resolved.parents:
        raise WorkspacePathError(f"Path escapes workspace root: {raw_path}")
    return resolved


class WorkspaceFileOps:
    """Atomic, workspace-confined file read, write, edit, list, and search service."""

    def __init__(
        self,
        workspace_root: Path = Path("/workspace"),
        max_read_bytes: int = 2_097_152,
    ) -> None:
        self.workspace_root = workspace_root.resolve(strict=False)
        self.max_read_bytes = max_read_bytes

    def _rel(self, resolved: Path) -> str:
        return (
            "."
            if resolved == self.workspace_root
            else resolved.relative_to(self.workspace_root).as_posix()
        )

    def read_file(
        self, path: str, start_line: int = 1, end_line: int | None = None
    ) -> ReadSlice:
        """Read UTF-8 text lines from start_line..end_line within max_read_bytes."""
        target = resolve_workspace_path(self.workspace_root, path)
        if not target.is_file():
            raise FileNotFoundError(path)
        raw = target.read_bytes()
        truncated = len(raw) > self.max_read_bytes
        if truncated:
            raw = raw[: self.max_read_bytes]
        lines = raw.decode("utf-8", errors="replace").splitlines()
        total = len(lines)
        start_idx = max(0, start_line - 1)
        stop_idx = total if end_line is None else min(total, end_line)
        return ReadSlice(
            path=self._rel(target),
            content="\n".join(lines[start_idx:stop_idx]),
            total_lines=total,
            truncated=truncated or stop_idx < total,
        )

    def write_file(self, path: str, content: str, create_dirs: bool = True) -> int:
        """Atomically write content inside workspace and return written byte count."""
        target = resolve_workspace_path(self.workspace_root, path)
        if create_dirs:
            target.parent.mkdir(parents=True, exist_ok=True)
        payload = content.encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(target.parent))
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
            os.replace(tmp_name, target)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        return len(payload)

    def edit_file(
        self, path: str, old_text: str, new_text: str, replace_all: bool = False
    ) -> tuple[int, int]:
        """Atomically replace old_text with new_text and return (bytes, count)."""
        target = resolve_workspace_path(self.workspace_root, path)
        text = target.read_text(encoding="utf-8")
        count = text.count(old_text)
        if count == 0:
            raise ValueError(f"Target text not found in {path}")
        if not replace_all:
            count = 1
            updated = text.replace(old_text, new_text, 1)
        else:
            updated = text.replace(old_text, new_text)
        return self.write_file(path, updated, create_dirs=False), count

    def list_dir(
        self, path: str = ".", recursive: bool = False, max_entries: int = 500
    ) -> list[DirItem]:
        """List files/directories inside path cleanly up to max_entries."""
        target = resolve_workspace_path(self.workspace_root, path)
        if not target.is_dir():
            raise NotADirectoryError(path)
        it = target.rglob("*") if recursive else target.iterdir()
        entries: list[DirItem] = []
        for child in sorted(it):
            resolved = child.resolve(strict=False)
            if (
                resolved != self.workspace_root
                and self.workspace_root not in resolved.parents
            ):
                continue
            entries.append(
                DirItem(
                    path=self._rel(resolved),
                    is_dir=resolved.is_dir(),
                    size=0 if resolved.is_dir() else resolved.stat().st_size,
                )
            )
            if len(entries) >= max_entries:
                break
        return entries

    def search_files(
        self,
        pattern: str,
        path: str = ".",
        glob: str | None = None,
        max_matches: int = 100,
    ) -> list[SearchHit]:
        """Search workspace files with ripgrep when available, else Python regex."""
        target = resolve_workspace_path(self.workspace_root, path)
        timeout = min(30, ResourceLimits().cmd_timeout_s)
        if rg := shutil.which("rg"):
            cmd = [rg, "--line-number", "--no-heading", "--color=never"]
            if glob:
                cmd.extend(["--glob", glob])
            cmd.extend(["-e", pattern, str(target)])
            proc = subprocess.run(  # noqa: S603
                cmd, capture_output=True, text=True, timeout=timeout, check=False
            )
            hits: list[SearchHit] = []
            for raw_line in proc.stdout.splitlines():
                parts = raw_line.split(":", 2)
                if len(parts) == 3 and parts[1].isdigit():
                    rel = self._rel(Path(parts[0]).resolve(strict=False))
                    hits.append(SearchHit(path=rel, line=int(parts[1]), text=parts[2]))
                    if len(hits) >= max_matches:
                        break
            return hits

        regex = re.compile(pattern)
        hits = []
        for p in sorted(target.rglob(glob or "*")):
            if not p.is_file() or p.stat().st_size > self.max_read_bytes:
                continue
            for idx, line in enumerate(
                p.read_text(encoding="utf-8", errors="replace").splitlines(), 1
            ):
                if regex.search(line):
                    hits.append(SearchHit(path=self._rel(p), line=idx, text=line))
                    if len(hits) >= max_matches:
                        return hits
        return hits


__all__ = [
    "DirItem",
    "ReadSlice",
    "SearchHit",
    "WorkspaceFileOps",
    "WorkspacePathError",
    "resolve_workspace_path",
]
