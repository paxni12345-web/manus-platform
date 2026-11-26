"""GUI play-macro tool replaying parameterized GuiActionSpec sequences."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable, ToolArgumentError

from .schema import TOOL_SPEC, GuiPlayMacroArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


def _substitute(value: Any, variables: dict[str, str]) -> Any:
    if not isinstance(value, str) or not variables:
        return value
    result = value
    for key, replacement in variables.items():
        result = result.replace(f"{{{key}}}", replacement)
    return result


class GuiPlayMacroTool(Tool):
    """Replay a recorded GUI macro with variable substitution."""

    args_model = GuiPlayMacroArgs
    args_schema = GuiPlayMacroArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiPlayMacroArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiPlayMacroArgs)
            else cast(GuiPlayMacroArgs, self.validate_args(args))
        )
        raw_steps = list(parsed.steps)
        if not raw_steps:
            macros = ctx.extra.get("gui_macros")
            if isinstance(macros, dict) and isinstance(
                macros.get(parsed.macro_name), list
            ):
                raw_steps = list(macros[parsed.macro_name])

        if not raw_steps:
            raise ToolArgumentError(
                f"Macro {parsed.macro_name!r} has no steps and was not found",
                field="macro_name",
            )

        executor, session_id = _resolve_executor(ctx)
        executed = 0

        for idx, raw_step in enumerate(raw_steps):
            step_payload = dict(raw_step)
            if "text" in step_payload:
                step_payload["text"] = _substitute(
                    step_payload["text"], parsed.variables
                )
            if "target_ref" in step_payload:
                step_payload["target_ref"] = _substitute(
                    step_payload["target_ref"], parsed.variables
                )
            try:
                action = GuiActionSpec.model_validate(step_payload)
            except Exception as exc:
                raise ToolArgumentError(
                    f"Invalid macro step at index {idx}: {exc}",
                    field="steps",
                ) from exc

            outcome = await executor.execute_gui_action(session_id, action)
            executed += 1

            if outcome.takeover_required is not None:
                return ToolResult(
                    ok=True,
                    output={
                        "macro_name": parsed.macro_name,
                        "executed_steps": executed,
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
                    output={
                        "macro_name": parsed.macro_name,
                        "executed_steps": executed,
                        "failed_step_index": idx,
                    },
                    error=ToolError(
                        code=ErrorCode.INTERNAL_ERROR,
                        message=outcome.error or f"Macro failed at step {idx}",
                    ),
                )

        return ToolResult(
            ok=True,
            output={
                "macro_name": parsed.macro_name,
                "executed_steps": executed,
                "total_steps": len(raw_steps),
            },
        )


TOOL = GuiPlayMacroTool()


def build_tool() -> GuiPlayMacroTool:
    """Construct the default GuiPlayMacroTool instance."""
    return GuiPlayMacroTool()


__all__ = ["TOOL", "GuiPlayMacroTool", "build_tool"]
