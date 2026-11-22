"""Cache-friendly prompt layout: stable prefix first, volatile suffix last."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from pydantic import BaseModel, Field

from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.tool import ToolSpec


class PromptSections(BaseModel):
    """Separated static prefix and volatile suffix sections."""

    system_prompt: str = ""
    tools: list[ToolSpec] = Field(default_factory=list)
    pinned_constraints: list[str] = Field(default_factory=list)
    volatile_timestamp: str = ""
    working_memory_text: str = ""
    recent_history: list[LLMMessage] = Field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CacheLayoutOutput:
    """Ordered prompt components with deterministic prefix hash."""

    prefix_text: str
    suffix_messages: list[LLMMessage]
    prefix_hash: str


def compute_prefix_hash(
    system_prompt: str,
    tools: list[ToolSpec],
    pinned_constraints: list[str],
) -> str:
    """Compute SHA-256 digest of the static prompt prefix only."""
    hasher = hashlib.sha256()
    hasher.update(system_prompt.encode("utf-8"))
    for spec in tools:
        payload = json.dumps(
            {
                "name": spec.name,
                "description": spec.description,
                "json_schema": spec.json_schema,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        hasher.update(payload.encode("utf-8"))
    for constraint in pinned_constraints:
        hasher.update(constraint.encode("utf-8"))
    return hasher.hexdigest()


class CacheLayoutPlanner:
    """Orders prompt sections so volatile fields never invalidate the cached prefix."""

    def build(self, sections: PromptSections) -> CacheLayoutOutput:
        """Assemble static prefix and volatile suffix separately."""
        prefix_parts: list[str] = []
        if sections.system_prompt.strip():
            prefix_parts.append(sections.system_prompt.strip())
        if sections.pinned_constraints:
            constraints_block = "\n".join(f"- {c}" for c in sections.pinned_constraints)
            prefix_parts.append(f"## Pinned Constraints\n{constraints_block}")
        prefix_text = "\n\n".join(prefix_parts)
        prefix_hash = compute_prefix_hash(
            sections.system_prompt,
            sections.tools,
            sections.pinned_constraints,
        )

        suffix_messages: list[LLMMessage] = []
        volatile_lines: list[str] = []
        if sections.volatile_timestamp.strip():
            volatile_lines.append(f"Timestamp: {sections.volatile_timestamp.strip()}")
        if sections.working_memory_text.strip():
            volatile_lines.append(
                f"Working Memory:\n{sections.working_memory_text.strip()}"
            )
        if volatile_lines:
            suffix_messages.append(
                LLMMessage(
                    role=LLMRole.user,
                    content=[TextBlock(text="\n".join(volatile_lines))],
                )
            )
        suffix_messages.extend(sections.recent_history)
        return CacheLayoutOutput(
            prefix_text=prefix_text,
            suffix_messages=suffix_messages,
            prefix_hash=prefix_hash,
        )
