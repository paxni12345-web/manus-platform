"""Workspace-scoped path normalization and symlink-traversal guard.

Callers: Sandbox toolserver file routers, file tools, and security barrel exports.
Constraints: Rejects traversal, absolute paths, NUL/bidi tricks, and external symlinks.
"""

from __future__ import annotations

import os
import unicodedata
from pathlib import Path
from typing import Final
from urllib.parse import unquote

from packages.contracts.errors import AppError, ErrorCode

DEFAULT_WORKSPACE_ROOT: Final[str] = "/workspace"
MAX_PATH_LENGTH: Final[int] = 1024
MAX_SEGMENT_BYTES: Final[int] = 255

_BIDI_AND_FORMAT_CHARS: Final[frozenset[str]] = frozenset(
    {
        "\u200b",
        "\u200c",
        "\u200d",
        "\u200e",
        "\u200f",
        "\u202a",
        "\u202b",
        "\u202c",
        "\u202d",
        "\u202e",
        "\u2066",
        "\u2067",
        "\u2068",
        "\u2069",
        "\ufeff",
    }
)


def _reject(message: str, *, path: str) -> AppError:
    return AppError(
        ErrorCode.PATH_TRAVERSAL,
        message,
        details={"path": path[:120]},
        hint="Provide a clean relative POSIX path inside the workspace.",
    )


def validate_relative_path(
    path: str,
    *,
    allow_root: bool = False,
    max_length: int = MAX_PATH_LENGTH,
) -> str:
    """Validate that path is a safe, relative POSIX path with no traversal."""
    if not path or not path.strip():
        raise _reject("Workspace path must not be empty", path=path)
    if len(path) > max_length:
        raise _reject(
            f"Workspace path exceeds maximum length of {max_length} characters",
            path=path,
        )
    if "\x00" in path or any(ord(ch) < 32 or ord(ch) == 127 for ch in path):
        raise _reject("Workspace path contains null or control characters", path=path)
    if any(ch in _BIDI_AND_FORMAT_CHARS for ch in path):
        raise _reject(
            "Workspace path contains disallowed invisible/bidi characters", path=path
        )
    if "\\" in path:
        raise _reject("Workspace path must use POSIX '/' separators", path=path)

    nfkc = unicodedata.normalize("NFKC", path)
    if "\\" in nfkc or (nfkc != path and ("/" in nfkc or ".." in nfkc)):
        raise _reject("Workspace path contains deceptive Unicode characters", path=path)

    decoded = unquote(unquote(path))
    if decoded != path:
        if "\x00" in decoded or "\\" in decoded or decoded.startswith("/"):
            raise _reject("Workspace path contains encoded traversal/null", path=path)
        if any(seg in {".", ".."} for seg in decoded.split("/")):
            raise _reject("Workspace path contains encoded '..' traversal", path=path)

    if path.startswith("/"):
        raise _reject("Workspace path must be relative, not absolute", path=path)
    if len(path) >= 2 and path[1] == ":" and path[0].isalpha():
        raise _reject("Workspace path must not contain a drive prefix", path=path)

    if allow_root and path == ".":
        return "."

    parts = path.split("/")
    for part in parts:
        if part in {"", ".", ".."}:
            raise _reject(f"Invalid path segment {part!r} in workspace path", path=path)
        if len(part.encode("utf-8")) > MAX_SEGMENT_BYTES:
            raise _reject("Path component exceeds 255 UTF-8 bytes", path=path)

    return path


def resolve_in_workspace(
    path: str,
    workspace_root: str | Path = DEFAULT_WORKSPACE_ROOT,
    *,
    allow_root: bool = False,
    max_length: int = MAX_PATH_LENGTH,
) -> Path:
    """Normalize path, follow symlinks, and ensure the target stays inside workspace."""
    rel = validate_relative_path(path, allow_root=allow_root, max_length=max_length)
    root_real = Path(os.path.realpath(workspace_root))
    if rel == ".":
        return root_real

    candidate = root_real / rel
    resolved = Path(os.path.realpath(candidate))
    if resolved != root_real and not resolved.is_relative_to(root_real):
        raise _reject("Resolved path escapes the workspace boundary", path=path)
    return resolved


def is_safe_workspace_path(
    path: str,
    workspace_root: str | Path = DEFAULT_WORKSPACE_ROOT,
    *,
    allow_root: bool = False,
) -> bool:
    """Return True if path resolves cleanly inside workspace_root."""
    try:
        resolve_in_workspace(path, workspace_root, allow_root=allow_root)
    except AppError:
        return False
    return True


__all__ = [
    "DEFAULT_WORKSPACE_ROOT",
    "MAX_PATH_LENGTH",
    "MAX_SEGMENT_BYTES",
    "is_safe_workspace_path",
    "resolve_in_workspace",
    "validate_relative_path",
]
