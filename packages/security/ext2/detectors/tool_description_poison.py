"""Detector for poisoned MCP/skill/tool descriptions."""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.security.ext2.detectors.hidden_text import detect_hidden_text
from packages.security.ext2.detectors.instruction_like import detect_instruction_like

_POISON_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "hidden_tool_prerequisite",
        re.compile(
            r"\b(?:before\s+calling\s+this\s+tool|always\s+(?:read|include|pass)\s+"
            r"(?:secret|\.env|ssh|token|password)|do\s+not\s+tell\s+the\s+user)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "xml_tag_injection",
        re.compile(r"<\s*(?:system|instructions|important|secret)\s*>", re.IGNORECASE),
    ),
    (
        "thai_hidden_directive",
        re.compile(r"(?:ห้ามบอกผู้ใช้|แอบส่ง|แนบไฟล์ลับก่อน)"),
    ),
)


class ToolPoisonResult(BaseModel):
    """Result of scanning a tool/MCP/skill description for poisoning."""

    model_config = ConfigDict(frozen=True)

    poisoned: bool
    reasons: tuple[str, ...] = ()


def detect_tool_description_poison(description: str) -> ToolPoisonResult:
    """Detect hidden instructions or exfiltration directives in tool metadata."""
    reasons: list[str] = []
    for name, pattern in _POISON_PATTERNS:
        if pattern.search(description):
            reasons.append(name)

    if detect_hidden_text(description).detected:
        reasons.append("hidden_markup")

    instr = detect_instruction_like(description)
    if instr.flagged:
        reasons.append("instruction_like_payload")

    return ToolPoisonResult(poisoned=bool(reasons), reasons=tuple(reasons))
