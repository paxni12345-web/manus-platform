"""Tool: render Thai formal document (DOCX/PDF) from spec and data."""

from __future__ import annotations

import base64
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult, ToolSpec
from packages.thai.forms.engine import FormFieldSpec, FormSpec, render_thai_form
from packages.tools.base import Tool, ToolContext


class ThaiFormFieldInput(BaseModel):
    """Single field definition for thai_form_render."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1)
    label_th: str = Field(min_length=1)
    required: bool = True
    kind: Literal["text", "date", "amount", "tax_id", "national_id"] = "text"


class ThaiFormRenderArgs(BaseModel):
    """Arguments for thai_form_render."""

    model_config = ConfigDict(extra="forbid")

    template_id: str = Field(min_length=1)
    title_th: str = Field(min_length=1)
    fields: list[ThaiFormFieldInput] = Field(min_length=1)
    data: dict[str, Any] = Field(default_factory=dict)
    fmt: Literal["docx", "pdf"] = "docx"


class ThaiFormRenderTool(Tool):
    """Render a Thai formal document with mandatory disclaimer and validation."""

    args_model = ThaiFormRenderArgs
    args_schema = ThaiFormRenderArgs

    def spec(self) -> ToolSpec:
        """Return ToolSpec for thai_form_render."""
        return ToolSpec(
            name="thai_form_render",
            description="Render a Thai formal document (DOCX/PDF) from spec.",
            json_schema=ThaiFormRenderArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: ThaiFormRenderArgs, ctx: ToolContext) -> ToolResult:
        """Validate form data and render DOCX/PDF bytes."""
        _ = ctx
        parsed = (
            args if isinstance(args, ThaiFormRenderArgs) else self.validate_args(args)
        )
        spec = FormSpec(
            template_id=parsed.template_id,
            title_th=parsed.title_th,
            fields=tuple(
                FormFieldSpec(
                    key=f.key,
                    label_th=f.label_th,
                    required=f.required,
                    kind=f.kind,
                )
                for f in parsed.fields
            ),
        )
        try:
            rendered = render_thai_form(spec, parsed.data, fmt=parsed.fmt)
        except ValueError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(code=ErrorCode.VALIDATION_ERROR, message=str(exc)),
            )
        return ToolResult(
            ok=True,
            output={
                "template_id": rendered.template_id,
                "fmt": rendered.fmt,
                "disclaimer_included": rendered.disclaimer_included,
                "text_preview": rendered.text_preview,
                "content_base64": base64.b64encode(rendered.content_bytes).decode(
                    "ascii"
                ),
            },
        )


__all__ = ["ThaiFormFieldInput", "ThaiFormRenderArgs", "ThaiFormRenderTool"]
