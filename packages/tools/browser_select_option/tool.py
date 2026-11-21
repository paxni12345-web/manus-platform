"""Browser select option tool implementation."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserSelectOptionArgs


class BrowserSelectOptionTool(Tool):
    """Select an option by value or label in a `<select>` element."""

    args_model = BrowserSelectOptionArgs
    args_schema = BrowserSelectOptionArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserSelectOptionArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserSelectOptionArgs)
            else cast(BrowserSelectOptionArgs, self.validate_args(args))
        )
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "select_option",
            {"index": parsed.index, "value": parsed.value, "label": parsed.label},
        )
        if raw.get("option_not_found"):
            avail = raw.get("available_options") or []
            raise ToolArgumentError(
                f"Option not found; available options: {avail}",
                field="value" if parsed.value is not None else "label",
            )
        selected = raw.get("selected") or parsed.value or parsed.label
        return ToolResult(
            ok=True,
            output=wrap_untrusted(
                f"Selected {selected!r} on element {parsed.index}",
                source="browser_select_option",
            ),
        )


def build_tool() -> BrowserSelectOptionTool:
    """Instantiate BrowserSelectOptionTool."""
    return BrowserSelectOptionTool()


TOOL = build_tool()
