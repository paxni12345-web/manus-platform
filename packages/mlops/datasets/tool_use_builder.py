"""Tool-use dataset builder validating schema versions at invocation time."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolSchemaSpec:
    """Versioned tool parameter schema active during trajectory execution."""

    tool_name: str
    schema_version: str
    required_args: frozenset[str]


@dataclass(frozen=True, slots=True)
class ToolInvocationRecord:
    """Recorded tool call and observation from an agent trajectory."""

    trajectory_id: str
    prompt: str
    tool_name: str
    schema_version: str
    arguments: dict[str, Any]
    observation: str


@dataclass(frozen=True, slots=True)
class ToolUseExample:
    """Validated tool-use training example bound to exact tool schema version."""

    trajectory_id: str
    prompt: str
    tool_name: str
    schema_version: str
    arguments: dict[str, Any]
    observation: str


class ToolUseBuilder:
    """Builds tool-use examples whose arguments match the recorded schema version."""

    def __init__(self, schemas: tuple[ToolSchemaSpec, ...]) -> None:
        self._registry: dict[tuple[str, str], ToolSchemaSpec] = {
            (s.tool_name, s.schema_version): s for s in schemas
        }

    def build(
        self, records: tuple[ToolInvocationRecord, ...]
    ) -> tuple[ToolUseExample, ...]:
        """Keep only invocations matching registered (tool, version) schema."""
        examples: list[ToolUseExample] = []
        for rec in records:
            spec = self._registry.get((rec.tool_name, rec.schema_version))
            if spec is None:
                continue
            if not spec.required_args.issubset(rec.arguments.keys()):
                continue
            examples.append(
                ToolUseExample(
                    trajectory_id=rec.trajectory_id,
                    prompt=rec.prompt,
                    tool_name=rec.tool_name,
                    schema_version=rec.schema_version,
                    arguments=dict(rec.arguments),
                    observation=rec.observation,
                )
            )
        return tuple(examples)
