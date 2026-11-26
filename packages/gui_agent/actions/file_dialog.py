"""File dialog helper for safely opening or saving files inside `/workspace`."""

from __future__ import annotations

from pathlib import PurePosixPath

from packages.gui_agent.types import Action, ActionKind


class FileDialogHelper:
    """Validates sandbox `/workspace` paths and builds file-dialog actions."""

    def __init__(self, workspace_root: str = "/workspace") -> None:
        self.workspace_root = PurePosixPath(workspace_root)

    def resolve_sandbox_path(self, path: str) -> str:
        """Validate that `path` resolves inside `workspace_root`."""
        candidate = PurePosixPath(path)
        if not candidate.is_absolute():
            candidate = self.workspace_root / candidate
        parts: list[str] = []
        for part in candidate.parts:
            if part in ("", "/"):
                continue
            if part == ".":
                continue
            if part == "..":
                if not parts:
                    raise ValueError(f"Path escapes workspace: {path!r}")
                parts.pop()
            else:
                parts.append(part)
        normalized = PurePosixPath("/", *parts)
        try:
            normalized.relative_to(self.workspace_root)
        except ValueError as exc:
            raise ValueError(
                f"Path {path!r} is outside {str(self.workspace_root)!r}"
            ) from exc
        return str(normalized)

    def build_select_file_actions(
        self, path: str, path_input_ref: str = "file_path_input"
    ) -> list[Action]:
        """Build actions to enter a validated `/workspace` path and confirm."""
        safe_path = self.resolve_sandbox_path(path)
        return [
            Action(kind=ActionKind.key, keys=("Control_L", "l")),
            Action(
                kind=ActionKind.type,
                target_ref=path_input_ref,
                text=safe_path,
            ),
            Action(kind=ActionKind.key, keys=("Return",)),
        ]


__all__ = ["FileDialogHelper"]
