"""Workspace path containment helpers rejecting traversal and symlink escapes.

Callers: ext2 file/code/media tools and unit tests.
Constraints: Imports only packages.contracts and packages.tools; <= 300 LOC.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from packages.contracts.errors import ErrorCode
from packages.tools.errors import PolicyDenied

DEFAULT_WORKSPACE_ROOT = "/workspace"


def validate_workspace_path(
    raw_path: str,
    *,
    workspace_root: str | Path = DEFAULT_WORKSPACE_ROOT,
    check_symlinks: bool = True,
) -> Path:
    """Resolve raw_path within workspace_root, rejecting traversal and symlinks."""
    if not raw_path or "\x00" in raw_path:
        raise PolicyDenied(
            f"Invalid workspace path: {raw_path!r}",
            policy="workspace_containment",
            code=ErrorCode.PATH_TRAVERSAL,
        )

    posix = PurePosixPath(raw_path)
    if ".." in posix.parts:
        raise PolicyDenied(
            f"Path traversal '..' is not allowed: {raw_path!r}",
            policy="workspace_containment",
            code=ErrorCode.PATH_TRAVERSAL,
        )

    root = Path(workspace_root).resolve()
    candidate = Path(raw_path) if posix.is_absolute() else (root / raw_path)

    if check_symlinks:
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise PolicyDenied(
                f"Path escapes workspace root {str(root)!r}: {raw_path!r}",
                policy="workspace_containment",
                code=ErrorCode.PATH_TRAVERSAL,
            ) from exc
        return resolved

    # Lexical containment check when check_symlinks=False
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise PolicyDenied(
            f"Path escapes workspace root {str(root)!r}: {raw_path!r}",
            policy="workspace_containment",
            code=ErrorCode.PATH_TRAVERSAL,
        ) from exc
    return candidate


__all__ = ["DEFAULT_WORKSPACE_ROOT", "validate_workspace_path"]
