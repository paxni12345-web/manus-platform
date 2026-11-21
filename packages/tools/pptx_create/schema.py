"""Argument schema and ToolSpec metadata for the pptx_create tool.

Callers: packages/tools/pptx_create/tool.py and tool registry.
Constraints: Validates workspace-relative .pptx path and DeckSpec slides.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "pptx_create"
TOOL_DESCRIPTION: Final[str] = (
    "Create a PowerPoint (.pptx) presentation from a structured slide deck spec.\n"
    "Use when generating slide decks with layouts, speaker notes, tables, and charts.\n"
    "Do not use for long-form prose reports; use docx_create or pdf_create instead.\n"
    "Caveat: Keep bullets concise and font_size_pt >= 18pt to avoid overflow warnings."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 90


class DeckSpecArgs(BaseModel):
    """Structured specification for building a PPTX presentation."""

    model_config = ConfigDict(extra="allow")

    title: str = Field(default="Presentation", description="Presentation title.")
    theme: str = Field(default="clean-light", description="Theme preset name.")
    notes: str | None = Field(default=None, description="Optional deck-level notes.")
    slides: list[dict[str, Any]] = Field(
        min_length=1,
        description="Ordered slide specs with layout, title, bullets/data, and notes.",
    )


class PptxCreateArgs(BaseModel):
    """Validated arguments for the pptx_create tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path ending in .pptx.",
    )
    spec: DeckSpecArgs = Field(description="Structured PPTX deck specification.")

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        rel = validate_workspace_relative_path(value)
        if not rel.lower().endswith(".pptx"):
            raise ValueError("path must end with .pptx")
        return rel


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for pptx_create."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=PptxCreateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "DeckSpecArgs", "PptxCreateArgs"]
