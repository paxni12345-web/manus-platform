"""Tool: convert numbers or THB amounts into Thai words (BahtText)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult, ToolSpec
from packages.thai.numbers.currency_th import format_thb
from packages.thai.numbers.number_words import baht_text, number_to_thai_words
from packages.tools.base import Tool, ToolContext


class ThaiNumberWordsArgs(BaseModel):
    """Arguments for thai_number_words."""

    model_config = ConfigDict(extra="forbid")

    value: str | int | float = Field(description="Numeric value or THB amount.")
    mode: Literal["baht_text", "number"] = Field(
        default="baht_text",
        description="Conversion mode: 'baht_text' or plain 'number'.",
    )


class ThaiNumberWordsTool(Tool):
    """Convert numbers or currency amounts into Thai reading words."""

    args_model = ThaiNumberWordsArgs
    args_schema = ThaiNumberWordsArgs

    def spec(self) -> ToolSpec:
        """Return ToolSpec for thai_number_words."""
        return ToolSpec(
            name="thai_number_words",
            description="Convert a numeric value or THB amount to Thai words.",
            json_schema=ThaiNumberWordsArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: ThaiNumberWordsArgs, ctx: ToolContext) -> ToolResult:
        """Execute Thai number words conversion."""
        _ = ctx
        parsed = (
            args if isinstance(args, ThaiNumberWordsArgs) else self.validate_args(args)
        )
        try:
            if parsed.mode == "baht_text":
                words = baht_text(parsed.value)
                formatted = format_thb(parsed.value, style="thai")
            else:
                words = number_to_thai_words(parsed.value)
                formatted = str(parsed.value)
        except Exception as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Invalid numeric value: {exc}",
                ),
            )
        return ToolResult(
            ok=True,
            output={"words": words, "formatted": formatted, "mode": parsed.mode},
        )


__all__ = ["ThaiNumberWordsArgs", "ThaiNumberWordsTool"]
