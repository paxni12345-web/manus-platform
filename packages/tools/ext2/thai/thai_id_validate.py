"""Tool: stateless Thai National ID / Tax ID mod-11 checksum validation.

Constraints: NEVER store or log raw 13-digit IDs; zero network/sandbox export.
"""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.thai.validators.national_id import mask_thai_id, validate_national_id
from packages.thai.validators.tax_id import validate_thai_tax_id
from packages.tools.base import Tool, ToolContext

logger = logging.getLogger(__name__)


class ThaiIdValidateArgs(BaseModel):
    """Arguments for thai_id_validate."""

    model_config = ConfigDict(extra="forbid")

    id_number: str = Field(min_length=1, description="13-digit Thai ID or Tax ID.")
    kind: Literal["national_id", "tax_id"] = Field(
        default="national_id",
        description="Validation kind: 'national_id' or 'tax_id'.",
    )


class ThaiIdValidateTool(Tool):
    """Validate 13-digit Thai National ID or Tax ID without storing or logging."""

    args_model = ThaiIdValidateArgs
    args_schema = ThaiIdValidateArgs

    def spec(self) -> ToolSpec:
        """Return ToolSpec for thai_id_validate."""
        return ToolSpec(
            name="thai_id_validate",
            description="Validate 13-digit Thai National ID or Tax ID checksum.",
            json_schema=ThaiIdValidateArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: ThaiIdValidateArgs, ctx: ToolContext) -> ToolResult:
        """Run stateless mod-11 validation without logging raw digits."""
        _ = ctx
        parsed = (
            args if isinstance(args, ThaiIdValidateArgs) else self.validate_args(args)
        )
        valid = (
            validate_national_id(parsed.id_number)
            if parsed.kind == "national_id"
            else validate_thai_tax_id(parsed.id_number)
        )
        masked = mask_thai_id(parsed.id_number)
        logger.info("Validated %s (%s): valid=%s", parsed.kind, masked, valid)
        return ToolResult(
            ok=True,
            output={
                "valid": valid,
                "kind": parsed.kind,
                "masked": masked,
            },
        )


__all__ = ["ThaiIdValidateArgs", "ThaiIdValidateTool"]
