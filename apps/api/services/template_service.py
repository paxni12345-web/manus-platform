"""Validate and instantiate TaskTemplates into runnable tasks.

Callers: apps/api/routers/templates.py and unit tests.
Constraints: ADR-013 compliant; sanitizes template variables against injection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.errors import AppError, ErrorCode

_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")
_DANGEROUS_CHARS_RE = re.compile(
    r"(<script|</?untrusted|ignore\s+previous\s+instructions)", re.IGNORECASE
)


@dataclass(frozen=True)
class TemplateSpec:
    """Registered task template definition."""

    id: str
    name: str
    category: str
    prompt_template: str
    variables: tuple[str, ...] = ()
    mode: str = "fast"


@dataclass
class TemplateService:
    """Manages builtin/custom TaskTemplates and safe variable substitution."""

    _templates: dict[str, TemplateSpec] = field(default_factory=dict)

    def register(self, spec: TemplateSpec) -> None:
        """Register a template specification."""
        self._templates[spec.id] = spec

    def list_templates(self) -> list[TemplateSpec]:
        """Return all registered templates."""
        return list(self._templates.values())

    def get_template(self, template_id: str) -> TemplateSpec:
        """Return template by ID or raise NOT_FOUND."""
        if template_id not in self._templates:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK, f"Template {template_id!r} not found"
            )
        return self._templates[template_id]

    def instantiate(
        self, template_id: str, variables: dict[str, Any]
    ) -> dict[str, Any]:
        """Validate required variables, sanitize values, and render prompt payload."""
        spec = self.get_template(template_id)
        missing = [
            v
            for v in spec.variables
            if v not in variables or not str(variables[v]).strip()
        ]
        if missing:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Missing required template variables: {', '.join(missing)}",
            )

        sanitized: dict[str, str] = {}
        for k, val in variables.items():
            s = str(val)
            if _DANGEROUS_CHARS_RE.search(s):
                raise AppError(
                    ErrorCode.VALIDATION_ERROR,
                    f"Unsafe template variable content in {k!r}",
                )
            sanitized[k] = s

        rendered = _VAR_RE.sub(
            lambda m: sanitized.get(m.group(1), m.group(0)),
            spec.prompt_template,
        )
        return {
            "template_id": spec.id,
            "mode": spec.mode,
            "prompt": rendered,
            "variables": sanitized,
        }
