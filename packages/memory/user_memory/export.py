"""Export user memory items as JSON or Markdown for PDPA portability.

Callers: MemoryService, API memory export endpoint, and unit tests.
Constraints: Never exports deleted or expired items unless explicitly included.
"""

from __future__ import annotations

import json

from packages.contracts.memory import MemoryItem


def export_memories_json(items: list[MemoryItem]) -> str:
    """Serialize MemoryItem list into formatted JSON."""
    payload = [item.model_dump(mode="json") for item in items]
    return json.dumps(payload, ensure_ascii=False, indent=2)


def export_memories_markdown(items: list[MemoryItem]) -> str:
    """Render MemoryItem list as a human-readable Markdown document."""
    if not items:
        return "# Memory Export\n\n_No memory items stored._\n"
    lines = ["# Memory Export", ""]
    for item in items:
        ts = item.created_at.isoformat()
        lines.append(
            f"- **[{item.scope.value}/{item.kind.value}]** {item.text} "
            f"_(source: {item.source or 'unknown'}, created: {ts})_"
        )
    return "\n".join(lines) + "\n"


__all__ = ["export_memories_json", "export_memories_markdown"]
