"""Browser full screenshot tool implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserScreenshotFullArgs

_MAX_SCREENSHOT_BYTES = 10 * 1024 * 1024


def _resolve_screenshot_path(workspace_dir: Path, save_path: str) -> Path:
    rel = save_path.strip().removeprefix("/workspace/").lstrip("/")
    root = workspace_dir.resolve()
    dst = (root / rel).resolve()
    if dst != root and root not in dst.parents:
        raise ToolArgumentError("save_path escapes workspace", field="save_path")
    return dst


def _read_size(dst: Path, raw: dict[str, Any]) -> int:
    size = int(raw.get("size_bytes") or (dst.stat().st_size if dst.is_file() else 0))
    if size > _MAX_SCREENSHOT_BYTES:
        if dst.is_file():
            dst.unlink()
        raise ToolArgumentError(
            "Screenshot exceeds max 10MB size limit", field="save_path"
        )
    return size


class BrowserScreenshotFullTool(Tool):
    """Capture a full-page or selector screenshot into `/workspace`."""

    args_model = BrowserScreenshotFullArgs
    args_schema = BrowserScreenshotFullArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserScreenshotFullArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserScreenshotFullArgs)
            else cast(BrowserScreenshotFullArgs, self.validate_args(args))
        )
        dst = _resolve_screenshot_path(Path(ctx.workspace_dir or "."), parsed.save_path)
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "screenshot_full",
            {"save_path": str(dst), "selector": parsed.selector},
        )
        size = _read_size(dst, raw)

        return ToolResult(
            ok=True,
            output={
                "summary": f"Saved screenshot to {parsed.save_path} ({size} bytes)",
                "path": str(dst),
                "size_bytes": size,
                "stitched": bool(raw.get("stitched", True)),
            },
        )


def build_tool() -> BrowserScreenshotFullTool:
    """Instantiate BrowserScreenshotFullTool."""
    return BrowserScreenshotFullTool()


TOOL = build_tool()
