"""Argument schema and ToolSpec for `browser_select_option`."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "browser_select_option"
TOOL_DESCRIPTION: Final[str] = (
    "Select an `<option>` inside a `<select>` dropdown element by snapshot index "
    "using either option `value` or visible `label`. Use for native HTML `<select>` "
    "elements; for custom dropdown menus use `browser_click`. Returns available "
    "options in the error if the requested value/label is not found."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 30
TOOL_READ_ONLY: Final[bool] = False


class BrowserSelectOptionArgs(BaseModel):
    """Arguments for selecting an option in a `<select>` element."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0, description="Snapshot element index of `<select>`.")
    value: str | None = Field(default=None, description="Option `value` attribute.")
    label: str | None = Field(default=None, description="Option visible text label.")

    @model_validator(mode="after")
    def _validate_choice(self) -> BrowserSelectOptionArgs:
        if self.value is None and self.label is None:
            raise ValueError("Provide either value or label")
        return self


def build_tool_spec() -> ToolSpec:
    """Build canonical ToolSpec for browser_select_option."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=BrowserSelectOptionArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()
