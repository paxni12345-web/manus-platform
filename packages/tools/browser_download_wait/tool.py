"""Browser download wait tool implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.sandbox.toolserver.services.download_manager import (
    DownloadBlockedError,
    DownloadManager,
)
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied, ToolTimeout
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserDownloadWaitArgs


class BrowserDownloadWaitTool(Tool):
    """Wait for a browser download in `/workspace/downloads` and scan it."""

    args_model = BrowserDownloadWaitArgs
    args_schema = BrowserDownloadWaitArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserDownloadWaitArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserDownloadWaitArgs)
            else cast(BrowserDownloadWaitArgs, self.validate_args(args))
        )
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "download_wait",
            {"timeout_s": parsed.timeout_s, "expect": parsed.expect},
        )
        if raw.get("timed_out"):
            raise ToolTimeout(
                "Browser download timed out", tool_name="browser_download_wait"
            )
        filename = str(raw.get("filename") or parsed.expect or "").strip()
        if not filename:
            raise ToolTimeout(
                "No downloaded file detected", tool_name="browser_download_wait"
            )

        dm = DownloadManager(workspace_root=Path(ctx.workspace_dir or "."))
        try:
            rec = dm.scan_and_accept(filename)
        except DownloadBlockedError as exc:
            raise PolicyDenied(str(exc)) from exc
        except FileNotFoundError as exc:
            raise ToolTimeout(str(exc), tool_name="browser_download_wait") from exc

        return ToolResult(
            ok=True,
            output=f"Downloaded {rec.filename} ({rec.size_bytes} bytes) -> {rec.path}",
        )


def build_tool() -> BrowserDownloadWaitTool:
    """Instantiate BrowserDownloadWaitTool."""
    return BrowserDownloadWaitTool()


TOOL = build_tool()
