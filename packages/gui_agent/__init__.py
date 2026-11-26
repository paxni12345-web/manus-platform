"""GUI agent package for desktop and mobile perception, grounding, and execution."""

from __future__ import annotations

from importlib import import_module
from typing import Any


def __getattr__(name: str) -> Any:
    """Lazily expose `GuiAgentService` without importing `service` at package import."""
    if name == "GuiAgentService":
        return getattr(import_module("packages.gui_agent.service"), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["GuiAgentService"]
