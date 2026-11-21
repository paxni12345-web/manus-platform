"""Browser upload file tool implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.sandbox.toolserver.services.file_chooser import (
    FileChooserError,
    FileChooserService,
)
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserUploadFileArgs


class BrowserUploadFileTool(Tool):
    """Upload a `/workspace` file into a `<input type=file>` element."""

    args_model = BrowserUploadFileArgs
    args_schema = BrowserUploadFileArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserUploadFileArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserUploadFileArgs)
            else cast(BrowserUploadFileArgs, self.validate_args(args))
        )
        chooser = FileChooserService(workspace_root=Path(ctx.workspace_dir or "."))
        try:
            resolved = chooser.resolve_upload_path(parsed.path)
        except FileChooserError as exc:
            raise ToolArgumentError(str(exc), field="path") from exc

        snap = ctx.extra.get("browser_snapshot")
        if isinstance(snap, dict) and isinstance(snap.get("elements"), list):
            elems = snap["elements"]
            if parsed.index < len(elems) and isinstance(elems[parsed.index], dict):
                el = elems[parsed.index]
                try:
                    chooser.validate_target_element(
                        str(el.get("tag", "input")), el.get("type")
                    )
                except FileChooserError as exc:
                    raise ToolArgumentError(str(exc), field="index") from exc

        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "upload_file", {"index": parsed.index, "path": str(resolved)}
        )
        if raw.get("invalid_element"):
            raise ToolArgumentError(
                "Target element is not <input type='file'>", field="index"
            )
        return ToolResult(
            ok=True,
            output=f"Uploaded {resolved.name} to element {parsed.index}",
        )


def build_tool() -> BrowserUploadFileTool:
    """Instantiate BrowserUploadFileTool."""
    return BrowserUploadFileTool()


TOOL = build_tool()
