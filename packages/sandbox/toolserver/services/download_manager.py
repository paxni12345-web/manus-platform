"""Download manager quarantining and scanning downloads in `/workspace/downloads`.

Callers: browser_download_wait tool and browser_controller.
Constraints: Blocks/quarantines executables & oversized files; <130 LOC.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

_BLOCKED_EXTENSIONS = frozenset(
    {
        ".exe",
        ".bat",
        ".cmd",
        ".sh",
        ".ps1",
        ".msi",
        ".dll",
        ".so",
        ".dylib",
        ".scr",
        ".vbs",
    }
)


class DownloadBlockedError(PermissionError):
    """Raised when a downloaded file is quarantined for unsafe extension or size."""


@dataclass(frozen=True)
class DownloadRecord:
    """Scanned download outcome."""

    filename: str
    path: Path
    size_bytes: int
    quarantined: bool = False
    reason: str = ""


@dataclass
class DownloadManager:
    """Validates downloaded files in `/workspace/downloads` and quarantines risks."""

    workspace_root: Path
    max_download_bytes: int = 100 * 1024 * 1024
    blocked_extensions: frozenset[str] = field(
        default_factory=lambda: _BLOCKED_EXTENSIONS
    )

    @property
    def downloads_dir(self) -> Path:
        """Return `/workspace/downloads` directory, creating it if needed."""
        d = self.workspace_root / "downloads"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def quarantine_dir(self) -> Path:
        """Return quarantine directory outside normal downloads."""
        d = self.workspace_root / ".quarantine"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def scan_and_accept(self, filename: str) -> DownloadRecord:
        """Scan `filename` inside downloads_dir; quarantine & raise if unsafe."""
        safe_name = Path(filename).name
        target = (self.downloads_dir / safe_name).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Downloaded file not found: {safe_name}")

        size = target.stat().st_size
        ext = target.suffix.lower()
        if ext in self.blocked_extensions:
            qpath = self.quarantine_dir / safe_name
            shutil.move(str(target), str(qpath))
            raise DownloadBlockedError(
                f"Quarantined blocked executable extension: {ext}"
            )
        if size > self.max_download_bytes:
            qpath = self.quarantine_dir / safe_name
            shutil.move(str(target), str(qpath))
            raise DownloadBlockedError(f"Quarantined oversized download: {size} bytes")

        return DownloadRecord(filename=safe_name, path=target, size_bytes=size)
