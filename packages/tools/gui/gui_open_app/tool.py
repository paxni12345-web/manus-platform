"""GUI open-app tool launching allowlisted applications via GuiToolExecutorPort."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionKind, GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied, SandboxUnavailable

from .schema import DEFAULT_APP_ALLOWLIST, TOOL_SPEC, GuiOpenAppArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiOpenAppTool(Tool):
    """Launch an allowlisted application in the sandboxed GUI environment."""

    args_model = GuiOpenAppArgs
    args_schema = GuiOpenAppArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiOpenAppArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiOpenAppArgs)
            else cast(GuiOpenAppArgs, self.validate_args(args))
        )
        normalized = parsed.app_name.strip().lower()
        custom_allowlist = ctx.extra.get("gui_app_allowlist")
        if isinstance(custom_allowlist, (set, frozenset, list, tuple)):
            allowlist = {str(item).strip().lower() for item in custom_allowlist}
        else:
            allowlist = set(DEFAULT_APP_ALLOWLIST)

        if normalized not in allowlist:
            raise PolicyDenied(
                f"Application {parsed.app_name!r} is not in the GUI allowlist",
                policy="gui_app_allowlist",
            )

        executor, session_id = _resolve_executor(ctx)
        action = GuiActionSpec(
            kind=GuiActionKind.open_app,
            text=normalized,
            keys=tuple(parsed.args),
        )
        outcome = await executor.execute_gui_action(session_id, action)

        if outcome.takeover_required is not None:
            return ToolResult(
                ok=True,
                output={
                    "app_name": normalized,
                    "takeover_required": outcome.takeover_required.value,
                },
                pause_signal=PauseSignal(
                    reason="takeover_required",
                    action=outcome.takeover_required.value,
                ),
            )

        if not outcome.ok:
            return ToolResult(
                ok=False,
                output={"app_name": normalized},
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=outcome.error or f"Failed to launch {normalized}",
                ),
            )

        return ToolResult(
            ok=True,
            output={
                "app_name": normalized,
                "args": list(parsed.args),
                "screen_changed": outcome.screen_changed,
                "screenshot_ref": outcome.screenshot_ref,
            },
        )


TOOL = GuiOpenAppTool()


def build_tool() -> GuiOpenAppTool:
    """Construct the default GuiOpenAppTool instance."""
    return GuiOpenAppTool()


__all__ = ["TOOL", "GuiOpenAppTool", "build_tool"]
