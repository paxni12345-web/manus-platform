"""Sandboxed file chooser resolving `/workspace` files safely for `<input type=file>`.

Callers: browser_upload_file tool and browser_controller.
Constraints: Enforces workspace path_guard; rejects non-file inputs; <100 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class FileChooserError(ValueError):
    """Raised when path escapes workspace, file is missing, or wrong element."""


@dataclass
class FileChooserService:
    """Validates upload paths inside workspace_root for Playwright upload."""

    workspace_root: Path
    max_file_bytes: int = 50 * 1024 * 1024

    def resolve_upload_path(self, raw_path: str) -> Path:
        """Resolve a relative or `/workspace/` path strictly inside workspace_root."""
        rel = raw_path.strip()
        if rel.startswith("/workspace/"):
            rel = rel.removeprefix("/workspace/")
        elif rel == "/workspace":
            rel = "."
        if rel.startswith("/"):
            raise FileChooserError(
                f"Absolute path outside workspace denied: {raw_path!r}"
            )
        root = self.workspace_root.resolve()
        candidate = (root / rel).resolve()
        if candidate != root and root not in candidate.parents:
            raise FileChooserError(f"Path escapes workspace: {raw_path!r}")
        if not candidate.is_file():
            raise FileChooserError(f"Upload file not found: {raw_path!r}")
        if candidate.stat().st_size > self.max_file_bytes:
            raise FileChooserError(
                f"File exceeds max upload size ({self.max_file_bytes} bytes)"
            )
        return candidate

    def validate_target_element(self, tag_name: str, input_type: str | None) -> None:
        """Ensure target DOM element is `<input type='file'>`."""
        if tag_name.lower() != "input" or (input_type or "").lower() != "file":
            raise FileChooserError(
                f"Element <{tag_name} type={input_type!r}> is not <input type='file'>"
            )
