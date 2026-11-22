"""Load builtin YAML TaskTemplates and user/org custom templates.

Callers: agent_core/templates/__init__.py, API template service.
Constraints: Validates every template against contracts.template.TaskTemplate.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Final

import yaml

from packages.contracts.template import TaskTemplate

BUILTIN_TEMPLATES_DIR: Final[Path] = Path(__file__).resolve().parent / "builtin"


class TemplateLoadError(ValueError):
    """Raised when a template YAML file is malformed or fails schema checks."""


def load_template_file(path: Path) -> TaskTemplate:
    """Parse and validate a single YAML file into a TaskTemplate."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise TemplateLoadError(f"Failed reading template {path.name}: {exc}") from exc
    if not isinstance(raw, dict):
        raise TemplateLoadError(f"Template {path.name} must be a YAML mapping")
    try:
        return TaskTemplate.model_validate(raw)
    except Exception as exc:
        raise TemplateLoadError(f"Invalid template {path.name}: {exc}") from exc


def load_builtin_templates(
    templates_dir: Path | None = None,
) -> dict[str, TaskTemplate]:
    """Load all *.yaml templates from templates_dir keyed by template id."""
    root = templates_dir or BUILTIN_TEMPLATES_DIR
    if not root.is_dir():
        raise TemplateLoadError(f"Templates directory not found: {root}")
    loaded: dict[str, TaskTemplate] = {}
    for yaml_path in sorted(root.glob("*.yaml")):
        tpl = load_template_file(yaml_path)
        loaded[tpl.id] = tpl
    return loaded


class TemplateLibrary:
    """Registry combining builtin templates with user/org custom templates."""

    def __init__(self, *, builtin_dir: Path | None = None) -> None:
        self._templates: dict[str, TaskTemplate] = load_builtin_templates(builtin_dir)

    def register(self, template: TaskTemplate) -> None:
        """Add or override a template in the library."""
        self._templates[template.id] = template

    def register_many(self, templates: Iterable[TaskTemplate]) -> None:
        """Register multiple custom templates."""
        for tpl in templates:
            self.register(tpl)

    def get(self, template_id: str) -> TaskTemplate:
        """Return template by ID or raise KeyError."""
        if template_id not in self._templates:
            raise KeyError(f"Unknown template_id: {template_id!r}")
        return self._templates[template_id]

    def list_all(self, *, category: str | None = None) -> list[TaskTemplate]:
        """List all templates, optionally filtered by category."""
        items = list(self._templates.values())
        if category:
            cat = category.strip().lower()
            items = [t for t in items if t.category.lower() == cat]
        return sorted(items, key=lambda t: t.id)
