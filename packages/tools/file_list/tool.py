"""Workspace directory listing tool with depth and hidden-file controls.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Read-only; enforces depth limit, hides dotfiles by default, caps at 500.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Final

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.file_list.schema import TOOL_SPEC, FileListArgs
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error

_MAX_ENTRIES: Final[int] = 500


def _relative_parts(entry_path: str, scope: str) -> list[str]:
    if scope == ".":
        rel = entry_path
    else:
        prefix = f"{scope.rstrip('/')}/"
        rel = (
            entry_path.removeprefix(prefix)
            if entry_path.startswith(prefix)
            else entry_path
        )
    return [part for part in PurePosixPath(rel).parts if part not in ("", ".")]


def _local_mtime_iso(entry_path: str, ctx: ToolContext) -> str | None:
    if ctx.workspace_path is None:
        return None
    try:
        resolved = resolve_in_workspace(entry_path, ctx.workspace_path)
        mtime = resolved.stat().st_mtime
    except (OSError, ValueError):
        return None
    return datetime.fromtimestamp(mtime, tz=UTC).isoformat()


class FileListTool(Tool):
    """List workspace files and folders up to depth and 500-entry limits."""

    args_model = FileListArgs
    args_schema = FileListArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for file_list."""
        return TOOL_SPEC

    async def run(self, args: FileListArgs, ctx: ToolContext) -> ToolResult:
        """Query /files/list, filter hidden/deep entries, and build compact tree."""
        scope = "." if args.path == "." else validate_workspace_relative_path(args.path)
        sandbox = SandboxBinding.from_context(ctx)

        try:
            resp = await sandbox.request(
                "GET",
                "/files/list",
                params={"path": scope, "recursive": True, "max_entries": 2000},
                idempotent=True,
            )
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Directory not found: {scope!r}",
                        hint="Verify the workspace-relative directory path.",
                        retryable=False,
                    ),
                )
            raise

        filtered: list[dict[str, object]] = []
        tree_lines: list[str] = []
        for item in list(resp.get("items", [])):
            if not isinstance(item, dict):
                continue
            entry_path = str(item.get("path", ""))
            if not entry_path or entry_path == scope:
                continue
            parts = _relative_parts(entry_path, scope)
            if not parts or len(parts) > args.depth:
                continue
            if not args.include_hidden and any(p.startswith(".") for p in parts):
                continue

            is_dir = bool(item.get("is_dir", False))
            size = int(item.get("size", 0))
            filtered.append(
                {
                    "path": entry_path,
                    "name": parts[-1],
                    "is_dir": is_dir,
                    "size": size,
                    "depth": len(parts),
                    "modified_at": _local_mtime_iso(entry_path, ctx),
                }
            )
            if len(filtered) <= _MAX_ENTRIES:
                indent = "  " * (len(parts) - 1)
                suffix = "/" if is_dir else f" ({size} B)"
                tree_lines.append(f"{indent}{parts[-1]}{suffix}")

        truncated = len(filtered) > _MAX_ENTRIES
        capped = filtered[:_MAX_ENTRIES]
        return ToolResult(
            ok=True,
            output={
                "path": scope,
                "depth": args.depth,
                "include_hidden": args.include_hidden,
                "entries": capped,
                "total_returned": len(capped),
                "truncated": truncated,
                "tree": "\n".join(tree_lines),
            },
        )


TOOL = FileListTool()


def build_tool() -> FileListTool:
    """Factory returning a configured FileListTool instance."""
    return FileListTool()


__all__ = ["TOOL", "FileListTool", "build_tool"]
