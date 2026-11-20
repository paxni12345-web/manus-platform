"""Targeted exact search-and-replace workspace file editing tool.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Requires exact match; rejects zero or ambiguous matches with hints.
"""

from __future__ import annotations

import difflib

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.file_edit.schema import TOOL_SPEC, FileEditArgs
from packages.tools.output_truncation import truncate_text
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error


def _build_diff(safe_rel: str, before: str, after: str) -> str:
    diff_lines = list(
        difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile=f"a/{safe_rel}",
            tofile=f"b/{safe_rel}",
            lineterm="",
            n=2,
        )
    )
    if not diff_lines:
        return ""
    return str(truncate_text("\n".join(diff_lines), max_bytes=4096).content)


class FileEditTool(Tool):
    """Apply an exact search-and-replace patch inside an existing file."""

    args_model = FileEditArgs
    args_schema = FileEditArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for file_edit."""
        return TOOL_SPEC

    async def run(self, args: FileEditArgs, ctx: ToolContext) -> ToolResult:
        """Validate target uniqueness, apply PATCH /files, and return compact diff."""
        safe_rel = validate_workspace_relative_path(args.path)
        sandbox = SandboxBinding.from_context(ctx)

        try:
            current = await sandbox.read_file(safe_rel, start_line=1, end_line=None)
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"File not found: {safe_rel!r}",
                        hint=(
                            "Verify the path with file_list or create it "
                            "with file_write."
                        ),
                        retryable=False,
                    ),
                )
            raise

        before = str(current.get("content", ""))
        matches = before.count(args.old)
        if matches == 0:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Exact target text was not found in {safe_rel!r}.",
                    hint=(
                        "Inspect the file with file_read and match whitespace verbatim."
                    ),
                    retryable=False,
                ),
            )
        if matches > 1 and not args.replace_all:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        f"Found {matches} occurrences of target text in {safe_rel!r}; "
                        "edit is ambiguous."
                    ),
                    hint=(
                        "Include more surrounding context in 'old' or "
                        "pass replace_all=True."
                    ),
                    retryable=False,
                ),
            )

        after = (
            before.replace(args.old, args.new)
            if args.replace_all
            else before.replace(args.old, args.new, 1)
        )
        res = await sandbox.request(
            "PATCH",
            "/files",
            json_body={
                "path": safe_rel,
                "old_text": args.old,
                "new_text": args.new,
                "replace_all": args.replace_all,
            },
        )
        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "replacements": int(
                    res.get("replacements", matches if args.replace_all else 1)
                ),
                "bytes_written": int(
                    res.get("bytes_written", len(after.encode("utf-8")))
                ),
                "diff": _build_diff(safe_rel, before, after),
            },
        )


TOOL = FileEditTool()


def build_tool() -> FileEditTool:
    """Factory returning a configured FileEditTool instance."""
    return FileEditTool()


__all__ = ["TOOL", "FileEditTool", "build_tool"]
