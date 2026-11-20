"""Argument schema and ToolSpec metadata for the ask_user tool.

Callers: packages/tools/ask_user/tool.py, tool registry, and schema utilities.
Constraints: Requires options when allow_free_text=False; blocks null bytes.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "ask_user"
TOOL_DESCRIPTION: Final[str] = (
    "Pause execution and ask the user a clarifying question with optional "
    "suggested choices until the user replies."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class AskUserArgs(BaseModel):
    """Validated arguments for pausing a task to ask the user a question."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=1,
        description="Question prompt displayed to the user.",
    )
    options: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="Optional list of quick-reply choices for the user.",
    )
    allow_free_text: bool = Field(
        default=True,
        description="Allow the user to answer with custom free-form text.",
    )

    @field_validator("question")
    @classmethod
    def _validate_question(cls, value: str) -> str:
        if "\x00" in value or not value.strip():
            raise ValueError("question must be non-empty and free of null bytes")
        return value

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[str]) -> list[str]:
        for option in value:
            if "\x00" in option or not option.strip():
                raise ValueError("each option must be non-empty and free of null bytes")
        return value

    @model_validator(mode="after")
    def _validate_answerable(self) -> AskUserArgs:
        if not self.allow_free_text and not self.options:
            raise ValueError("options must be non-empty when allow_free_text is False")
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for ask_user."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=AskUserArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "AskUserArgs",
    "build_tool_spec",
]
