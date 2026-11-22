"""Outbound PII and secret scanner prior to external communication tools.

Callers: agent_core/tool_dispatcher.py, agent_core/safety/__init__.py.
Constraints: Flags API keys, JWTs, credit card numbers, and Thai National IDs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Final

_PII_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("API_KEY", re.compile(r"\b(?:sk|pk|ghp|xoxb)-[A-Za-z0-9_-]{16,}\b")),
    ("BEARER_JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("CREDIT_CARD", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
    ("THAI_NATIONAL_ID", re.compile(r"\b\d-\d{4}-\d{5}-\d{2}-\d\b")),
    ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)


@dataclass(frozen=True, slots=True)
class PiiFinding:
    """Single detected PII or secret category in an outbound payload."""

    category: str
    masked_sample: str


@dataclass(slots=True)
class PiiScanResult:
    """Result of scanning an outbound payload for PII or secrets."""

    clean: bool
    requires_confirmation: bool = False
    findings: list[PiiFinding] = field(default_factory=list)


def scan_outbound_payload(text: str) -> PiiScanResult:
    """Scan outbound text (email/slack/post) for sensitive PII or credentials."""
    findings: list[PiiFinding] = []
    for category, pattern in _PII_PATTERNS:
        match = pattern.search(text)
        if match:
            raw = match.group(0)
            masked = raw[:4] + "***" + raw[-2:] if len(raw) > 8 else "***"
            findings.append(PiiFinding(category=category, masked_sample=masked))

    return PiiScanResult(
        clean=len(findings) == 0,
        requires_confirmation=len(findings) > 0,
        findings=findings,
    )
