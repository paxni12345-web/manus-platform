"""Argument schema and ToolSpec metadata for the ocr_extract tool.

Callers: packages/tools/ocr_extract/tool.py and tool registry.
Constraints: Validates image/PDF path, language code (th, en, th+en), and max_pages.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "ocr_extract"
TOOL_DESCRIPTION: Final[str] = (
    "Extract text and bounding-box regions from scanned images or PDFs using OCR.\n"
    "Use when reading scanned Thai/English documents, receipts, or screenshots.\n"
    "Do not use for native digital text or DOCX; use file_read instead.\n"
    "Caveat: Large PDFs are truncated at max_pages (default 20) to bound latency."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 120


class OcrExtractArgs(BaseModel):
    """Validated arguments for the ocr_extract tool."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(
        min_length=1,
        description="Workspace-relative POSIX path to an image or PDF.",
    )
    lang: str = Field(
        default="th+en",
        description="OCR language(s), e.g. 'th', 'en', or 'th+en'.",
    )
    max_pages: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Maximum PDF pages to OCR before truncating.",
    )

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for ocr_extract."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=OcrExtractArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=True,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = ["TOOL_NAME", "TOOL_RISK", "TOOL_SPEC", "OcrExtractArgs"]
