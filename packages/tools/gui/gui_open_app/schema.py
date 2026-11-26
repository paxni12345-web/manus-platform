"""Argument schema and ToolSpec metadata for the gui_open_app tool."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "gui_open_app"
TOOL_DESCRIPTION: Final[str] = (
    "Launch an allowlisted desktop or mobile application inside the GUI sandbox."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.medium
TOOL_TIMEOUT_S: Final[int] = 60
TOOL_READ_ONLY: Final[bool] = False

DEFAULT_APP_ALLOWLIST: Final[frozenset[str]] = frozenset(
    {
        "libreoffice",
        "writer",
        "calc",
        "impress",
        "gimp",
        "inkscape",
        "audacity",
        "kdenlive",
        "firefox",
        "chrome",
        "terminal",
        "file_manager",
        "thunar",
        "text_editor",
        "mousepad",
        "gedit",
        "settings",
        "android_settings",
        "line",
    }
)


class GuiOpenAppArgs(BaseModel):
    """Validated arguments for opening an allowlisted GUI application."""

    model_config = ConfigDict(extra="forbid")

    app_name: str = Field(
        min_length=1,
        max_length=128,
        description="Application identifier from the sandbox allowlist.",
    )
    args: list[str] = Field(
        default_factory=list,
        max_length=16,
        description="Optional launch arguments or target file path.",
    )


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for gui_open_app."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=GuiOpenAppArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "DEFAULT_APP_ALLOWLIST",
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "GuiOpenAppArgs",
    "build_tool_spec",
]
