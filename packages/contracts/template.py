"""Task template, variable declaration, and instantiation contracts.

Callers: db template_repo/seeds, API templates router, and agent_core.
Constraints: Every {{var}} placeholder in prompt must be declared in variables.
"""

from __future__ import annotations

import re
from typing import Final, Literal

from pydantic import BaseModel, Field, model_validator

from packages.contracts.task import TaskMode

_PLACEHOLDER_RE: Final[re.Pattern[str]] = re.compile(
    r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}"
)


class TemplateVariable(BaseModel):
    """Typed parameter definition for a reusable task template."""

    key: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z_][a-zA-Z0-9_]*$")
    label: str = Field(min_length=1, max_length=120)
    type: Literal["string", "number", "boolean", "select"] = "string"
    required: bool = True
    default: str | None = None
    options: list[str] = Field(default_factory=list)


class TaskTemplate(BaseModel):
    """Reusable parameterized task prompt template."""

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=120)
    description: str = ""
    prompt: str = Field(min_length=1)
    variables: list[TemplateVariable] = Field(default_factory=list)
    category: str = Field(default="general", min_length=1, max_length=64)
    recommended_tools: list[str] = Field(default_factory=list)
    mode: TaskMode = TaskMode.fast

    @model_validator(mode="after")
    def _validate_prompt_variables(self) -> TaskTemplate:
        keys = [v.key for v in self.variables]
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate variable keys in TaskTemplate")
        declared = set(keys)
        referenced = set(_PLACEHOLDER_RE.findall(self.prompt))
        missing = sorted(referenced - declared)
        if missing:
            raise ValueError(
                f"Prompt references undeclared template variables: {', '.join(missing)}"
            )
        return self


class TemplateInstantiateRequest(BaseModel):
    """User-supplied variable values to instantiate a TaskTemplate into a task."""

    template_id: str = Field(min_length=1)
    values: dict[str, str] = Field(default_factory=dict)


__all__ = [
    "TaskTemplate",
    "TemplateInstantiateRequest",
    "TemplateVariable",
]
