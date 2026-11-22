"""Task templates library and safe variable renderer."""

from __future__ import annotations

from packages.agent_core.templates.library import (
    TemplateLibrary,
    TemplateLoadError,
    load_builtin_templates,
)
from packages.agent_core.templates.renderer import (
    MissingTemplateVariableError,
    render_template_prompt,
)

__all__ = [
    "MissingTemplateVariableError",
    "TemplateLibrary",
    "TemplateLoadError",
    "load_builtin_templates",
    "render_template_prompt",
]
