"""Tool: generate PromptPay EMVCo QR payload for display/confirm only."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult, ToolSpec
from packages.thai.payments.promptpay_qr import generate_promptpay_payload
from packages.thai.payments.qr_verify import verify_promptpay_payload
from packages.tools.base import Tool, ToolContext


class PromptPayQrMakeArgs(BaseModel):
    """Arguments for promptpay_qr_make."""

    model_config = ConfigDict(extra="forbid")

    target: str = Field(
        min_length=10,
        description=(
            "PromptPay mobile (10 digits), National/Tax ID (13), or e-wallet (15)."
        ),
    )
    amount: str | float | int | None = Field(
        default=None,
        description="Optional positive THB amount.",
    )


class PromptPayQrMakeTool(Tool):
    """Generate a PromptPay EMVCo QR payload (display only, never initiates payment)."""

    args_model = PromptPayQrMakeArgs
    args_schema = PromptPayQrMakeArgs

    def spec(self) -> ToolSpec:
        """Return ToolSpec for promptpay_qr_make."""
        return ToolSpec(
            name="promptpay_qr_make",
            description="Generate an EMVCo PromptPay QR payload string (display only).",
            json_schema=PromptPayQrMakeArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: PromptPayQrMakeArgs, ctx: ToolContext) -> ToolResult:
        """Build and verify a PromptPay EMVCo QR payload."""
        _ = ctx
        parsed = (
            args if isinstance(args, PromptPayQrMakeArgs) else self.validate_args(args)
        )
        try:
            payload = generate_promptpay_payload(parsed.target, amount=parsed.amount)
        except ValueError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(code=ErrorCode.VALIDATION_ERROR, message=str(exc)),
            )
        verification = verify_promptpay_payload(payload)
        return ToolResult(
            ok=True,
            output={
                "payload": payload,
                "crc16": payload[-4:],
                "verified": verification.valid,
                "amount": verification.amount,
                "target_type": verification.target_type,
                "display_only": True,
            },
        )


__all__ = ["PromptPayQrMakeArgs", "PromptPayQrMakeTool"]
