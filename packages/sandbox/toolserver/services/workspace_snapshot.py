"""Workspace tar+zstd snapshot creation and traversal-safe restoration.

Creates excluded workspace archives using zstandard (with gzip fallback) and
validates every TarInfo member before extracting during restore.
"""

from __future__ import annotations

import fnmatch
import importlib
import io
import os
import shutil
import tarfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from packages.contracts.sandbox import ResourceLimits

DEFAULT_EXCLUDES: frozenset[str] = frozenset(
    {
        ".git",
        "__pycache__",
        "node_modules",
        ".venv",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "*.pyc",
        "*.pyo",
    }
)
DEFAULT_MAX_RESTORE_BYTES = ResourceLimits().disk_mb * 1024 * 1024


class SnapshotError(ValueError):
    """Raised when snapshot creation or safe restoration fails validation."""


@dataclass(frozen=True, slots=True)
class SnapshotManifest:
    """Summary metadata for a created or restored workspace archive."""

    archive_path: str
    compression: str
    file_count: int
    bytes_total: int


def _is_excluded(rel_posix: str, patterns: frozenset[str]) -> bool:
    """Return True if any path segment or basename matches an exclude pattern."""
    parts = PurePosixPath(rel_posix).parts
    for part in parts:
        for pat in patterns:
            if fnmatch.fnmatch(part, pat):
                return True
    for pat in patterns:
        if fnmatch.fnmatch(rel_posix, pat):
            return True
    return False


def create_workspace_snapshot(
    workspace_root: Path,
    output_path: Path,
    *,
    extra_excludes: tuple[str, ...] = (),
) -> SnapshotManifest:
    """Archive workspace_root into a .tar.zst (or .tar.gz fallback) snapshot."""
    root = workspace_root.resolve(strict=False)
    if not root.is_dir():
        raise SnapshotError(f"workspace_root is not a directory: {root}")

    excludes = DEFAULT_EXCLUDES | frozenset(extra_excludes)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_archive = output_path.with_name(f".{output_path.name}.tmp")

    tar_buf = io.BytesIO()
    file_count = 0
    bytes_total = 0
    with tarfile.open(fileobj=tar_buf, mode="w:") as tf:
        for current, dirnames, filenames in os.walk(root, followlinks=False):
            cur_path = Path(current)
            rel_dir = cur_path.relative_to(root).as_posix()
            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                rel = dname if rel_dir == "." else f"{rel_dir}/{dname}"
                if not _is_excluded(rel, excludes):
                    kept_dirs.append(dname)
            dirnames[:] = kept_dirs

            for fname in sorted(filenames):
                fpath = cur_path / fname
                if fpath.is_symlink():
                    continue
                rel = fname if rel_dir == "." else f"{rel_dir}/{fname}"
                if _is_excluded(rel, excludes):
                    continue
                stat = fpath.stat()
                tf.add(fpath, arcname=rel, recursive=False)
                file_count += 1
                bytes_total += int(stat.st_size)

    tar_bytes = tar_buf.getvalue()
    compression = _write_compressed(tar_bytes, tmp_archive, output_path.name)
    os.replace(tmp_archive, output_path)
    return SnapshotManifest(
        archive_path=str(output_path),
        compression=compression,
        file_count=file_count,
        bytes_total=bytes_total,
    )


def _write_compressed(raw_tar: bytes, dest: Path, target_name: str) -> str:
    """Compress raw tar bytes via zstd (preferred) or gzip fallback."""
    wants_gzip = target_name.endswith((".tar.gz", ".tgz"))
    if not wants_gzip:
        try:
            zstd = importlib.import_module("zstandard")
            cctx = zstd.ZstdCompressor(level=3)
            dest.write_bytes(cctx.compress(raw_tar))
            return "zstd"
        except ImportError:
            pass
    import gzip

    dest.write_bytes(gzip.compress(raw_tar, compresslevel=6))
    return "gzip"


def _read_decompressed_tar(archive_path: Path) -> tuple[bytes, str]:
    """Read raw tar payload from a zstd, gzip, or plain tar archive."""
    raw = archive_path.read_bytes()
    if raw[:4] == b"\x28\xb5\x2f\xfd" or archive_path.name.endswith(".zst"):
        try:
            zstd = importlib.import_module("zstandard")
            dctx = zstd.ZstdDecompressor()
            return bytes(dctx.decompress(raw)), "zstd"
        except ImportError as exc:
            raise SnapshotError(
                "zstandard is required to extract zstd snapshots"
            ) from exc
    if raw[:2] == b"\x1f\x8b":
        import gzip

        return gzip.decompress(raw), "gzip"
    return raw, "tar"


def _validate_tar_member(
    member: tarfile.TarInfo, target_root: Path, running_total: int, max_bytes: int
) -> Path:
    """Reject links, special files, traversal paths, and oversized extractions."""
    if member.issym() or member.islnk() or member.isdev() or member.isfifo():
        raise SnapshotError(f"forbidden archive entry type: {member.name!r}")
    if member.size < 0 or running_total + member.size > max_bytes:
        raise SnapshotError("archive exceeds maximum allowed restored size")

    posix = PurePosixPath(member.name)
    if posix.is_absolute() or ".." in posix.parts:
        raise SnapshotError(f"path traversal in archive member: {member.name!r}")

    dest = (target_root / Path(*posix.parts)).resolve(strict=False)
    if dest != target_root and target_root not in dest.parents:
        raise SnapshotError(f"archive member escapes target_dir: {member.name!r}")
    return dest


def restore_workspace_snapshot(
    archive_path: Path,
    target_dir: Path,
    *,
    max_restore_bytes: int = DEFAULT_MAX_RESTORE_BYTES,
) -> SnapshotManifest:
    """Validate and safely restore a workspace snapshot into target_dir."""
    if not archive_path.is_file():
        raise SnapshotError(f"snapshot archive not found: {archive_path}")

    target_root = target_dir.resolve(strict=False)
    target_root.mkdir(parents=True, exist_ok=True)
    raw_tar, compression = _read_decompressed_tar(archive_path)

    file_count = 0
    bytes_total = 0
    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as tf:
        members = tf.getmembers()
        resolved_targets: list[tuple[tarfile.TarInfo, Path]] = []
        for member in members:
            dest = _validate_tar_member(
                member, target_root, bytes_total, max_restore_bytes
            )
            bytes_total += max(0, int(member.size))
            resolved_targets.append((member, dest))

        for member, dest in resolved_targets:
            if member.isdir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            if member.isfile():
                dest.parent.mkdir(parents=True, exist_ok=True)
                extracted = tf.extractfile(member)
                if extracted is None:
                    raise SnapshotError(f"unable to read member: {member.name!r}")
                with extracted, dest.open("wb") as out_f:
                    shutil.copyfileobj(extracted, out_f)
                file_count += 1

    return SnapshotManifest(
        archive_path=str(archive_path),
        compression=compression,
        file_count=file_count,
        bytes_total=bytes_total,
    )
