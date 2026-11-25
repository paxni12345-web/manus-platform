"""Tool: parse, validate, and normalize unstructured Thai addresses."""

from __future__ import annotations

from dataclasses import asdict

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.thai.address.gazetteer import validate_address_hierarchy
from packages.thai.address.normalizer import normalize_thai_address
from packages.thai.address.parser import parse_thai_address
from packages.tools.base import Tool, ToolContext


class ThaiAddressParseArgs(BaseModel):
    """Arguments for thai_address_parse."""

    model_config = ConfigDict(extra="forbid")

    address: str = Field(min_length=1, description="Raw Thai address text.")


class ThaiAddressParseTool(Tool):
    """Parse and normalize a Thai postal address with gazetteer check."""

    args_model = ThaiAddressParseArgs
    args_schema = ThaiAddressParseArgs

    def spec(self) -> ToolSpec:
        """Return ToolSpec for thai_address_parse."""
        return ToolSpec(
            name="thai_address_parse",
            description="Parse and normalize a Thai address string.",
            json_schema=ThaiAddressParseArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: ThaiAddressParseArgs, ctx: ToolContext) -> ToolResult:
        """Parse, check hierarchy, and normalize Thai address."""
        _ = ctx
        parsed_args = (
            args if isinstance(args, ThaiAddressParseArgs) else self.validate_args(args)
        )
        addr = parse_thai_address(parsed_args.address)
        hierarchy_ok, hierarchy_error = validate_address_hierarchy(
            subdistrict=addr.subdistrict,
            district=addr.district,
            province=addr.province,
            postal_code=addr.postal_code,
        )
        return ToolResult(
            ok=True,
            output={
                "components": asdict(addr),
                "normalized": normalize_thai_address(addr),
                "hierarchy_valid": hierarchy_ok,
                "hierarchy_error": hierarchy_error,
            },
        )


__all__ = ["ThaiAddressParseArgs", "ThaiAddressParseTool"]
