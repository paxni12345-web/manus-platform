"""Workspace file reading tool supporting text ranges, documents, and images.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Strictly workspace-relative; extracts PDF/DOCX/XLSX and returns ImageBlock.
"""

from __future__ import annotations

import asyncio
import base64
import shlex
from pathlib import PurePosixPath
from typing import Final

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.llm import ImageBlock
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import resolve_in_workspace
from packages.tools.base import SandboxPort, Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.file_read.schema import TOOL_NAME, TOOL_SPEC, FileReadArgs
from packages.tools.output_truncation import truncate_tool_output
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error

_DOC_EXTENSIONS: Final[frozenset[str]] = frozenset({".pdf", ".docx", ".xlsx", ".pptx"})
_IMAGE_MIME_TYPES: Final[dict[str, str]] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def _not_found_result(path: str) -> ToolResult:
    return ToolResult(
        ok=False,
        error=ToolError(
            code=ErrorCode.NOT_FOUND_FILE,
            message=f"File not found: {path!r}",
            hint="Verify the workspace-relative path using file_list or file_search.",
            retryable=False,
        ),
    )


async def _read_image_bytes(
    sandbox: SandboxPort, safe_rel: str, ctx: ToolContext
) -> bytes | ToolResult:
    if ctx.workspace_path is not None:
        target = resolve_in_workspace(safe_rel, ctx.workspace_path)
        if target.is_file():
            return await asyncio.to_thread(target.read_bytes)
        if target.exists():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        f"Target path is a directory, not an image file: {safe_rel!r}"
                    ),
                    retryable=False,
                ),
            )
    py_code = (
        "import base64, pathlib, sys; "
        f"p = pathlib.Path('/workspace/{safe_rel}'); "
        "sys.exit(44) if not p.is_file() else "
        "print(base64.b64encode(p.read_bytes()).decode())"
    )
    raw = await sandbox.exec_shell(f"python3 -c {shlex.quote(py_code)}", timeout_s=15)
    if int(raw.get("exit_code", 1)) != 0:
        return _not_found_result(safe_rel)
    return base64.b64decode(str(raw.get("stdout", "")).strip())


class FileReadTool(Tool):
    """Read UTF-8 text files, extract rich documents, or encode workspace images."""

    args_model = FileReadArgs
    args_schema = FileReadArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for file_read."""
        return TOOL_SPEC

    async def _read_document(
        self, sandbox: SandboxPort, safe_rel: str, args: FileReadArgs, ctx: ToolContext
    ) -> ToolResult:
        max_chars = max(100, min(args.max_bytes, 500_000))
        try:
            resp = await sandbox.request(
                "POST",
                "/files/extract",
                json_body={"path": safe_rel, "max_chars": max_chars},
            )
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return _not_found_result(safe_rel)
            raise

        text = str(resp.get("text", ""))
        trunc = await truncate_tool_output(
            text, ctx=ctx, tool_name=TOOL_NAME, max_bytes=args.max_bytes
        )
        was_truncated = bool(resp.get("truncated", False) or trunc.was_truncated)
        out: dict[str, object] = {
            "path": str(resp.get("path", safe_rel)),
            "kind": "document",
            "format": str(resp.get("format", "")),
            "content": str(trunc.content),
            "pages_or_sheets": int(resp.get("pages_or_sheets", 0)),
            "truncated": was_truncated,
            "offload_path": trunc.offload_path,
        }
        if was_truncated:
            out["hint"] = (
                f"Document text truncated to {args.max_bytes} bytes; "
                "raise max_bytes or inspect offload_path."
            )
        return ToolResult(ok=True, output=out)

    async def _read_image(
        self,
        sandbox: SandboxPort,
        safe_rel: str,
        mime: str,
        args: FileReadArgs,
        ctx: ToolContext,
    ) -> ToolResult:
        loaded = await _read_image_bytes(sandbox, safe_rel, ctx)
        if isinstance(loaded, ToolResult):
            return loaded
        if len(loaded) > args.max_bytes:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        f"Image size ({len(loaded)} bytes) exceeds max_bytes "
                        f"({args.max_bytes})."
                    ),
                    hint="Increase max_bytes (up to 5242880) to read this image.",
                    retryable=False,
                ),
            )
        encoded = base64.b64encode(loaded).decode("ascii")
        block = ImageBlock(media_type=mime, data_or_ref=encoded).model_dump(mode="json")
        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "kind": "image",
                "mime": mime,
                "bytes": len(loaded),
                "image_block": block,
                "truncated": False,
            },
        )

    async def run(self, args: FileReadArgs, ctx: ToolContext) -> ToolResult:
        """Dispatch file reading across document extraction, images, and text."""
        safe_rel = validate_workspace_relative_path(args.path)
        sandbox = SandboxBinding.from_context(ctx)
        ext = PurePosixPath(safe_rel).suffix.lower()

        if ext in _DOC_EXTENSIONS:
            return await self._read_document(sandbox, safe_rel, args, ctx)
        if ext in _IMAGE_MIME_TYPES:
            return await self._read_image(
                sandbox, safe_rel, _IMAGE_MIME_TYPES[ext], args, ctx
            )

        start_line = args.start_line or 1
        try:
            resp = await sandbox.read_file(
                safe_rel, start_line=start_line, end_line=args.end_line
            )
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return _not_found_result(safe_rel)
            raise

        text = str(resp.get("content", ""))
        trunc = await truncate_tool_output(
            text, ctx=ctx, tool_name=TOOL_NAME, max_bytes=args.max_bytes
        )
        was_truncated = bool(resp.get("truncated", False) or trunc.was_truncated)
        out: dict[str, object] = {
            "path": str(resp.get("path", safe_rel)),
            "kind": "text",
            "content": str(trunc.content),
            "total_lines": int(resp.get("total_lines", len(text.splitlines()))),
            "start_line": start_line,
            "end_line": args.end_line,
            "truncated": was_truncated,
            "offload_path": trunc.offload_path,
        }
        if was_truncated:
            out["hint"] = (
                f"Output truncated to {args.max_bytes} bytes; pass start_line/end_line "
                "or inspect offload_path."
            )
        return ToolResult(ok=True, output=out)


TOOL = FileReadTool()


def build_tool() -> FileReadTool:
    """Factory returning a configured FileReadTool instance."""
    return FileReadTool()


__all__ = ["TOOL", "FileReadTool", "build_tool"]
