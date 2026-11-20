"""Upload security scanner verifying size, extension, MIME, zip bombs, and macros.

Callers: API upload completion handler and security barrel exports.
Constraints: Depends only on mime_sniffer, contracts/errors, and config/limits.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Final

from pydantic import BaseModel

from packages.config.limits import MAX_UPLOAD_FILE_BYTES
from packages.contracts.errors import AppError, ErrorCode
from packages.security.mime_sniffer import sniff_mime

MAX_ZIP_ENTRIES: Final[int] = 1000
MAX_ZIP_UNCOMPRESSED_BYTES: Final[int] = 200 * 1024 * 1024
MAX_ZIP_COMPRESSION_RATIO: Final[float] = 100.0

ALLOWED_UPLOAD_EXTENSIONS: Final[frozenset[str]] = frozenset(
    {
        ".txt",
        ".md",
        ".csv",
        ".tsv",
        ".json",
        ".yaml",
        ".yml",
        ".pdf",
        ".docx",
        ".xlsx",
        ".pptx",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".zip",
        ".py",
        ".sql",
        ".html",
    }
)

_EXT_EXPECTED_MIMES: Final[dict[str, frozenset[str]]] = {
    ".pdf": frozenset({"application/pdf"}),
    ".png": frozenset({"image/png"}),
    ".jpg": frozenset({"image/jpeg"}),
    ".jpeg": frozenset({"image/jpeg"}),
    ".webp": frozenset({"image/webp"}),
    ".gif": frozenset({"image/gif"}),
    ".zip": frozenset({"application/zip"}),
    ".docx": frozenset(
        {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
    ),
    ".xlsx": frozenset(
        {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
    ),
    ".pptx": frozenset(
        {"application/vnd.openxmlformats-officedocument.presentationml.presentation"}
    ),
}

_BLOCKED_MIMES: Final[frozenset[str]] = frozenset(
    {
        "application/x-elf",
        "application/vnd.microsoft.portable-executable",
        "application/x-mach-binary",
        "application/x-ole-storage",
        "application/vnd.ms-word.document.macroEnabled.12",
        "application/vnd.ms-excel.sheet.macroEnabled.12",
        "application/vnd.ms-powerpoint.presentation.macroEnabled.12",
    }
)

_TEXT_EQUIVALENT_MIMES: Final[frozenset[str]] = frozenset(
    {
        "text/plain",
        "text/csv",
        "text/tab-separated-values",
        "text/markdown",
        "application/json",
        "application/yaml",
        "text/yaml",
        "text/x-python",
        "application/sql",
        "text/html",
    }
)


class UploadScanResult(BaseModel):
    """Metadata produced after an uploaded payload passes all security checks."""

    ok: bool = True
    filename: str
    extension: str
    detected_mime: str
    size_bytes: int
    zip_entry_count: int = 0


def _reject(message: str, *, details: dict[str, object] | None = None) -> AppError:
    return AppError(
        ErrorCode.VALIDATION_ERROR,
        message,
        details=details,
        hint="Upload a non-empty supported document, image, text, or clean archive.",
    )


def _validate_filename(filename: str) -> tuple[str, str]:
    if not filename or not filename.strip():
        raise _reject("Filename must not be empty")
    if "\x00" in filename or "/" in filename or "\\" in filename:
        raise _reject("Filename must not contain path separators or null bytes")
    if filename in {".", ".."}:
        raise _reject("Invalid filename")
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise _reject(
            f"File extension {ext or '<none>'!r} is not permitted for upload",
            details={"extension": ext},
        )
    return filename, ext


def _scan_zip_archive(
    data: bytes,
    *,
    max_entries: int,
    max_uncompressed_bytes: int,
    max_compression_ratio: float,
) -> int:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise _reject("Uploaded archive is corrupt or invalid ZIP data") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > max_entries:
            raise _reject(
                f"Archive exceeds maximum entry limit of {max_entries}",
                details={"entry_count": len(infos)},
            )
        total_uncompressed = 0
        for info in infos:
            entry_name = info.filename
            if (
                "\x00" in entry_name
                or "\\" in entry_name
                or entry_name.startswith("/")
                or ".." in entry_name.split("/")
            ):
                raise _reject(
                    "Archive contains unsafe traversal entry path",
                    details={"entry": entry_name[:120]},
                )
            lower_entry = entry_name.lower()
            if lower_entry.endswith(("vbaproject.bin", ".docm", ".xlsm", ".pptm")):
                raise _reject("Macro-enabled content inside archive is forbidden")

            total_uncompressed += info.file_size
            if total_uncompressed > max_uncompressed_bytes:
                raise _reject("Archive exceeds uncompressed limit (zip bomb guard)")
            if info.file_size > 0:
                comp = max(info.compress_size, 1)
                if (info.file_size / comp) > max_compression_ratio:
                    raise _reject("Archive compression ratio exceeds zip bomb limit")
        return len(infos)


def _mimes_compatible(declared: str, detected: str) -> bool:
    decl = declared.split(";", maxsplit=1)[0].strip().lower()
    det = detected.split(";", maxsplit=1)[0].strip().lower()
    if decl == det:
        return True
    if decl in _TEXT_EQUIVALENT_MIMES and det in _TEXT_EQUIVALENT_MIMES:
        return True
    return False


def scan_upload(
    filename: str,
    data: bytes,
    *,
    declared_mime: str | None = None,
    max_bytes: int = MAX_UPLOAD_FILE_BYTES,
    max_zip_entries: int = MAX_ZIP_ENTRIES,
    max_uncompressed_bytes: int = MAX_ZIP_UNCOMPRESSED_BYTES,
    max_compression_ratio: float = MAX_ZIP_COMPRESSION_RATIO,
) -> UploadScanResult:
    """Validate uploaded bytes for size, extension, magic MIME, and zip bombs."""
    clean_name, ext = _validate_filename(filename)
    size_bytes = len(data)
    if size_bytes <= 0:
        raise _reject("Uploaded file must not be empty")
    if size_bytes > max_bytes:
        raise _reject(
            f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes",
            details={"size_bytes": size_bytes, "max_bytes": max_bytes},
        )

    detected_mime = sniff_mime(data, filename=clean_name)
    if detected_mime in _BLOCKED_MIMES:
        raise _reject(
            f"Detected disallowed or macro-enabled file type: {detected_mime}",
            details={"detected_mime": detected_mime},
        )

    if expected := _EXT_EXPECTED_MIMES.get(ext):
        if detected_mime not in expected:
            raise _reject(
                f"File contents ({detected_mime}) do not match extension {ext}",
                details={"extension": ext, "detected_mime": detected_mime},
            )

    if declared_mime is not None and not _mimes_compatible(
        declared_mime, detected_mime
    ):
        raise _reject(
            f"Declared MIME {declared_mime!r} mismatches detected {detected_mime!r}",
            details={"declared_mime": declared_mime, "detected_mime": detected_mime},
        )

    zip_entries = 0
    if ext in {".zip", ".docx", ".xlsx", ".pptx"}:
        zip_entries = _scan_zip_archive(
            data,
            max_entries=max_zip_entries,
            max_uncompressed_bytes=max_uncompressed_bytes,
            max_compression_ratio=max_compression_ratio,
        )

    return UploadScanResult(
        ok=True,
        filename=clean_name,
        extension=ext,
        detected_mime=detected_mime,
        size_bytes=size_bytes,
        zip_entry_count=zip_entries,
    )
