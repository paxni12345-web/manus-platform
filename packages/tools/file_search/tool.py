"""Workspace file search tool supporting filename glob and regex grep modes.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Read-only; validates regex syntax and caps results at max_results.
"""

from __future__ import annotations

import fnmatch
import re
from pathlib import PurePosixPath

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.file_search.schema import TOOL_SPEC, FileSearchArgs
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error


def _relative_to_scope(entry_path: str, scope: str) -> str:
    if scope == ".":
        return entry_path
    prefix = f"{scope.rstrip('/')}/"
    return (
        entry_path.removeprefix(prefix) if entry_path.startswith(prefix) else entry_path
    )


def _glob_matches(
    entry_path: str, scope: str, pattern: str, *, case_sensitive: bool
) -> bool:
    rel = _relative_to_scope(entry_path, scope)
    pat = pattern
    rel_cmp = rel if case_sensitive else rel.lower()
    pat_cmp = pat if case_sensitive else pat.lower()

    if "/" in pat_cmp:
        if fnmatch.fnmatchcase(rel_cmp, pat_cmp):
            return True
        if pat_cmp.startswith("**/"):
            stripped = pat_cmp.removeprefix("**/")
            return fnmatch.fnmatchcase(rel_cmp, stripped) or fnmatch.fnmatchcase(
                PurePosixPath(rel_cmp).name, stripped
            )
        return False
    return fnmatch.fnmatchcase(PurePosixPath(rel_cmp).name, pat_cmp)


class FileSearchTool(Tool):
    """Search workspace paths by glob wildcard or file contents by regex."""

    args_model = FileSearchArgs
    args_schema = FileSearchArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for file_search."""
        return TOOL_SPEC

    async def _run_grep(
        self, args: FileSearchArgs, scope: str, ctx: ToolContext
    ) -> ToolResult:
        try:
            re.compile(args.pattern)
        except re.error as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Invalid regex pattern {args.pattern!r}: {exc}",
                    hint=(
                        "Provide a valid Python regular expression or use mode='glob'."
                    ),
                    retryable=False,
                ),
            )

        effective = args.pattern if args.case_sensitive else f"(?i:{args.pattern})"
        sandbox = SandboxBinding.from_context(ctx)
        try:
            resp = await sandbox.request(
                "POST",
                "/files/search",
                json_body={
                    "pattern": effective,
                    "path": scope,
                    "max_matches": min(1000, args.max_results + 1),
                },
            )
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Search scope not found: {scope!r}",
                        hint="Verify path with file_list.",
                        retryable=False,
                    ),
                )
            raise

        items = [item for item in list(resp.get("items", [])) if isinstance(item, dict)]
        truncated = len(items) > args.max_results
        matches = [
            {
                "path": str(item.get("path", "")),
                "line": int(item.get("line", 1)),
                "text": str(item.get("text", "")),
            }
            for item in items[: args.max_results]
        ]
        return ToolResult(
            ok=True,
            output={
                "mode": "grep",
                "pattern": args.pattern,
                "path": scope,
                "matches": matches,
                "count": len(matches),
                "truncated": truncated,
            },
        )

    async def _run_glob(
        self, args: FileSearchArgs, scope: str, ctx: ToolContext
    ) -> ToolResult:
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
                        message=f"Search scope not found: {scope!r}",
                        hint="Verify path with file_list.",
                        retryable=False,
                    ),
                )
            raise

        matched: list[dict[str, object]] = []
        for item in list(resp.get("items", [])):
            if not isinstance(item, dict) or item.get("is_dir"):
                continue
            entry_path = str(item.get("path", ""))
            if _glob_matches(
                entry_path, scope, args.pattern, case_sensitive=args.case_sensitive
            ):
                matched.append({"path": entry_path, "size": int(item.get("size", 0))})

        truncated = len(matched) > args.max_results
        capped = matched[: args.max_results]
        return ToolResult(
            ok=True,
            output={
                "mode": "glob",
                "pattern": args.pattern,
                "path": scope,
                "matches": capped,
                "count": len(capped),
                "truncated": truncated,
            },
        )

    async def run(self, args: FileSearchArgs, ctx: ToolContext) -> ToolResult:
        """Dispatch file search in glob or grep mode."""
        scope = (
            "."
            if args.path in (None, ".")
            else validate_workspace_relative_path(args.path)
        )
        if args.mode == "grep":
            return await self._run_grep(args, scope, ctx)
        return await self._run_glob(args, scope, ctx)


TOOL = FileSearchTool()


def build_tool() -> FileSearchTool:
    """Factory returning a configured FileSearchTool instance."""
    return FileSearchTool()


__all__ = ["TOOL", "FileSearchTool", "build_tool"]
