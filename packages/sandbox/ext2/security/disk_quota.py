"""Per-sandbox disk space, file count, and single-file size quota enforcement."""

from __future__ import annotations

from dataclasses import dataclass


class DiskQuotaError(OSError):
    """Raised immediately when a write would exceed sandbox disk quotas."""


@dataclass(frozen=True, slots=True)
class DiskQuotaLimits:
    """Quota bounds for a sandbox filesystem."""

    max_total_bytes: int
    max_files: int
    max_file_bytes: int


class SandboxDiskQuota:
    """Enforce disk, file-count, and file-size quotas without hanging the host."""

    def __init__(self, limits: DiskQuotaLimits) -> None:
        self.limits = limits
        self._files: dict[str, int] = {}

    @property
    def used_bytes(self) -> int:
        return sum(self._files.values())

    @property
    def file_count(self) -> int:
        return len(self._files)

    def write_file(self, path: str, size_bytes: int) -> None:
        """Validate and record a file write, raising DiskQuotaError on breach."""
        if size_bytes < 0:
            raise ValueError("size_bytes must be non-negative")
        if size_bytes > self.limits.max_file_bytes:
            raise DiskQuotaError(
                f"File {path} ({size_bytes} B) exceeds max_file_bytes "
                f"({self.limits.max_file_bytes} B)"
            )

        is_new = path not in self._files
        if is_new and self.file_count + 1 > self.limits.max_files:
            raise DiskQuotaError(
                f"File count limit exceeded (max_files={self.limits.max_files})"
            )

        existing = self._files.get(path, 0)
        projected_total = self.used_bytes - existing + size_bytes
        if projected_total > self.limits.max_total_bytes:
            raise DiskQuotaError(
                f"Disk quota exceeded: {projected_total} B > "
                f"{self.limits.max_total_bytes} B"
            )

        self._files[path] = size_bytes

    def delete_file(self, path: str) -> None:
        """Remove a tracked file and reclaim its quota."""
        self._files.pop(path, None)
