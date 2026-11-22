"""Safe template prompt renderer with required-var validation & injection guard.

Callers: agent_core/templates/__init__.py, API template instantiation.
Constraints: Rejects missing required variables; wraps suspicious values untrusted.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Final

from packages.contracts.template import TaskTemplate
from packages.security.injection_detector import detect_prompt_injection
from packages.security.untrusted_wrapper import wrap_untrusted

_VAR_RE: Final[re.Pattern[str]] = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")


class MissingTemplateVariableError(ValueError):
    """Raised when one or more required template variables are missing."""


def _sanitize_var_value(key: str, value: str) -> str:
    cleaned = value.replace("{{", "{ {").replace("}}", "} }").strip()
    scan = detect_prompt_injection(cleaned)
    if scan.flagged:
        return wrap_untrusted(cleaned, source=f"template_var:{key}")
    return cleaned


def render_template_prompt(
    template: TaskTemplate,
    values: Mapping[str, str],
) -> str:
    """Substitute declared variables into template.prompt safely."""
    resolved: dict[str, str] = {}
    missing: list[str] = []

    for var in template.variables:
        raw_val = values.get(var.key)
        if raw_val is None or not str(raw_val).strip():
            if var.default is not None:
                raw_val = var.default
            elif var.required:
                missing.append(var.key)
                continue
            else:
                raw_val = ""
        resolved[var.key] = _sanitize_var_value(var.key, str(raw_val))

    if missing:
        raise MissingTemplateVariableError(
            f"Missing required template variable(s): {', '.join(missing)}"
        )

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        return resolved.get(key, "")

    return _VAR_RE.sub(_replace, template.prompt).strip()
