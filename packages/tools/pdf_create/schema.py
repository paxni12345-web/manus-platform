"""Argument schema and ToolSpec metadata for the pdf_create tool.

Callers: packages/tools/pdf_create/tool.py and tool registry.
Constraints: Accepts either structured PdfSpec, template, or raw HTML.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "pdf_create"
TOOL_DESCRIPTION: Final[str] = (
    "Create a PDF (.pdf) document from a structured PdfSpec, named template, or HTML.\n"
    "Use when delivering print-ready reports, letters, quotes, or resumes.\n"
    "Do not use for editable Word documents; use docx_create instead.\n"
    "Caveat: Provide either spec or html (not both); validates Thai glyphs and fonts."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 90


class PdfCreateArgs(BaseModel):
    """Validated arguments for the pdf_create tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path ending in .pdf.",
    )
    spec: dict[str, Any] | None = Field(
        default=None,
        description="Structured PdfSpec or template data dictionary.",
    )
    html: str | None = Field(
        default=None,
        description="Raw HTML string to print to PDF via Chromium.",
    )
    template: str | None = Field(
        default=None,
        description="Optional template name: report, letter, quote, resume.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        rel = validate_workspace_relative_path(value)
        if not rel.lower().endswith(".pdf"):
            raise ValueError("path must end with .pdf")
        return rel

    @model_validator(mode="after")
    def _validate_source(self) -> PdfCreateArgs:
        if self.spec is None and self.html is None:
            raise ValueError("Either 'spec' or 'html' must be provided")
        return self


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for pdf_create."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=PdfCreateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "PdfCreateArgs"]
