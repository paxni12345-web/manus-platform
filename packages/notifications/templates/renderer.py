"""Sandboxed autoescaping Jinja2 template renderer for th/en notifications.

Callers: EmailChannel, SlackChannel, LineChannel, and template unit tests.
Constraints: Uses SandboxedEnvironment(autoescape=True) to prevent XSS/SSTI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import FileSystemLoader, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

_TEMPLATE_DIR = Path(__file__).resolve().parent


class TemplateRenderer:
    """Renders bilingual notification `.j2` templates with strict HTML escaping."""

    def __init__(self, template_dir: Path = _TEMPLATE_DIR) -> None:
        self._env = SandboxedEnvironment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(
                enabled_extensions=("j2", "html"), default=True
            ),
        )

    def render(
        self,
        template_name: str,
        *,
        context: dict[str, Any] | None = None,
        locale: str = "th",
    ) -> str:
        """Render `<template_name>.j2` with locale (`th` or `en`) and context."""
        filename = (
            template_name if template_name.endswith(".j2") else f"{template_name}.j2"
        )
        tpl = self._env.get_template(filename)
        ctx = dict(context or {})
        ctx["locale"] = "en" if locale == "en" else "th"
        return tpl.render(**ctx)


__all__ = ["TemplateRenderer"]
