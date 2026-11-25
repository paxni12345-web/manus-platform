"""Tool: convert Thai linguistic register while preserving numbers/names."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult, ToolSpec
from packages.thai.nlp.register import RegisterLevel, classify_register
from packages.thai.nlp.register_convert import PoliteParticle, convert_register
from packages.tools.base import Tool, ToolContext


class ThaiRegisterConvertArgs(BaseModel):
    """Arguments for thai_register_convert."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, description="Thai text to convert.")
    target: RegisterLevel = Field(
        default=RegisterLevel.formal,
        description="Target register: formal, semi_formal, casual, or spoken.",
    )
    particle: PoliteParticle = Field(
        default="none",
        description="Optional polite ending particle: none, ครับ, ค่ะ, or นะ.",
    )


class ThaiRegisterConvertTool(Tool):
    """Convert Thai text between formal and casual registers."""

    args_model = ThaiRegisterConvertArgs
    args_schema = ThaiRegisterConvertArgs

    def spec(self) -> ToolSpec:
        """Return ToolSpec for thai_register_convert."""
        return ToolSpec(
            name="thai_register_convert",
            description="Convert Thai text register with optional polite particle.",
            json_schema=ThaiRegisterConvertArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: ThaiRegisterConvertArgs, ctx: ToolContext) -> ToolResult:
        """Execute Thai register conversion."""
        _ = ctx
        parsed = (
            args
            if isinstance(args, ThaiRegisterConvertArgs)
            else self.validate_args(args)
        )
        try:
            source_level = classify_register(parsed.text)
            converted = convert_register(
                parsed.text, target=parsed.target, particle=parsed.particle
            )
        except ValueError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(code=ErrorCode.VALIDATION_ERROR, message=str(exc)),
            )
        return ToolResult(
            ok=True,
            output={
                "source_register": source_level.value,
                "target_register": parsed.target.value,
                "converted_text": converted,
            },
        )


__all__ = ["ThaiRegisterConvertArgs", "ThaiRegisterConvertTool"]
