"""Browser download manager: completion, size/type, and basic safety checks.

Callers: browser_ext2 file_download_flow pattern, pdf_in_browser.
Constraints: ADR-003 compliant; no Playwright dependency.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

_PARTIAL_SUFFIXES = (".crdownload", ".part", ".tmp", ".download")
_BLOCKED_EXTENSIONS = frozenset({".exe", ".bat", ".cmd", ".scr", ".ps1", ".vbs"})
_EICAR_PREFIX = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!"
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True, slots=True)
class DownloadInspection:
    """Result of inspecting a downloaded file."""

    complete: bool
    safe: bool
    normalized_name: str
    size_bytes: int
    sha256: str
    detected_kind: str
    reason: str


def normalize_filename(name: str) -> str:
    """Sanitize a download filename while preserving extension."""
    base = Path(name).name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned or "download.bin"


def _detect_kind(data: bytes, suffix: str) -> str:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "zip"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"MZ"):
        return "pe_executable"
    if suffix == ".csv":
        return "csv"
    return "binary"


def inspect_download(
    path: Path,
    *,
    expected_size: int | None = None,
    allowed_extensions: frozenset[str] | None = None,
) -> DownloadInspection:
    """Verify download completeness, extension safety, and basic malware signatures."""
    if not path.exists():
        return DownloadInspection(
            complete=False,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=0,
            sha256="",
            detected_kind="missing",
            reason="file_missing",
        )

    lower_name = path.name.lower()
    if any(lower_name.endswith(sfx) for sfx in _PARTIAL_SUFFIXES):
        return DownloadInspection(
            complete=False,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=path.stat().st_size,
            sha256="",
            detected_kind="partial",
            reason="partial_download_suffix",
        )

    data = path.read_bytes()
    size_bytes = len(data)
    if size_bytes == 0:
        return DownloadInspection(
            complete=False,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=0,
            sha256="",
            detected_kind="empty",
            reason="empty_file",
        )

    if expected_size is not None and size_bytes != expected_size:
        return DownloadInspection(
            complete=False,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=size_bytes,
            sha256=hashlib.sha256(data).hexdigest(),
            detected_kind="truncated",
            reason=f"size_mismatch:{size_bytes}!={expected_size}",
        )

    suffix = path.suffix.lower()
    kind = _detect_kind(data, suffix)
    digest = hashlib.sha256(data).hexdigest()

    if _EICAR_PREFIX in data:
        return DownloadInspection(
            complete=True,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=size_bytes,
            sha256=digest,
            detected_kind=kind,
            reason="malware_signature_eicar",
        )

    if suffix in _BLOCKED_EXTENSIONS or kind == "pe_executable":
        return DownloadInspection(
            complete=True,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=size_bytes,
            sha256=digest,
            detected_kind=kind,
            reason=f"blocked_executable:{suffix or kind}",
        )

    if allowed_extensions is not None and suffix not in allowed_extensions:
        return DownloadInspection(
            complete=True,
            safe=False,
            normalized_name=normalize_filename(path.name),
            size_bytes=size_bytes,
            sha256=digest,
            detected_kind=kind,
            reason=f"disallowed_extension:{suffix}",
        )

    return DownloadInspection(
        complete=True,
        safe=True,
        normalized_name=normalize_filename(path.name),
        size_bytes=size_bytes,
        sha256=digest,
        detected_kind=kind,
        reason="ok",
    )
