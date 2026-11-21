"""Browser tabs tool implementation."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserTabsArgs


class BrowserTabsTool(Tool):
    """List, switch, close, or open browser tabs up to max 8."""

    args_model = BrowserTabsArgs
    args_schema = BrowserTabsArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserTabsArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserTabsArgs)
            else cast(BrowserTabsArgs, self.validate_args(args))
        )
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "tabs",
            {"action": parsed.action, "index": parsed.index, "url": parsed.url},
        )
        if raw.get("tab_limit_exceeded"):
            raise ToolArgumentError(
                "Maximum of 8 open browser tabs exceeded", field="action"
            )
        tabs = raw.get("tabs") or []
        lines = [
            f"[{t.get('index', i)}] {t.get('title', '')} ({t.get('url', '')})"
            for i, t in enumerate(tabs)
        ]
        text = wrap_untrusted(
            "\n".join(lines) or f"tab action={parsed.action} ok", source="browser_tabs"
        )
        return ToolResult(
            ok=True,
            output={
                "summary": text,
                "tabs": tabs,
                "active_index": raw.get("active_index"),
            },
        )


def build_tool() -> BrowserTabsTool:
    """Instantiate BrowserTabsTool."""
    return BrowserTabsTool()


TOOL = build_tool()
