"""Argument schema and ToolSpec metadata for the docx_create tool.

Callers: packages/tools/docx_create/tool.py and tool registry.
Constraints: Validates workspace-relative .docx path and structured DocSpec.
"""

from __future__ import annotations

from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "docx_create"
TOOL_DESCRIPTION: Final[str] = (
    "Create a formatted Microsoft Word (.docx) document from a structured block spec.\n"
    "Use for reports, memos, or proposals with headings, tables, TOC, and citations.\n"
    "Do not use for plain text or markdown files; use file_write instead.\n"
    "Caveat: Avoid skipping heading levels (e.g. H1 -> H3); add image alt text."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 60


class DocxSpecArgs(BaseModel):
    """Structured specification for building a DOCX file."""

    model_config = ConfigDict(extra="allow")

    title: str = Field(default="", description="Optional document title.")
    theme: str = Field(
        default="clean-light",
        description="Theme preset: clean-light, dark-pro, warm-paper, mono, vivid.",
    )
    toc: bool = Field(default=False, description="Include Table of Contents.")
    language: str = Field(
        default="en", description="Primary document language (en/th)."
    )
    blocks: list[dict[str, Any]] = Field(
        min_length=1,
        description="Ordered content blocks (heading, paragraph, table, image, etc.).",
    )


class DocxCreateArgs(BaseModel):
    """Validated arguments for the docx_create tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path ending in .docx.",
    )
    spec: DocxSpecArgs = Field(description="Structured DOCX document specification.")

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        rel = validate_workspace_relative_path(value)
        if not rel.lower().endswith(".docx"):
            raise ValueError("path must end with .docx")
        return rel


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for docx_create."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=DocxCreateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=False,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "DocxCreateArgs", "DocxSpecArgs"]
