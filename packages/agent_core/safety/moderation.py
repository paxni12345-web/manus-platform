"""Pre-task semantic request moderation (allow, deny, clarify).

Callers: agent_core/runtime.py, agent_core/safety/__init__.py.
Constraints: Polite refusal for harmful/illegal requests; clarify ambiguous high-risk.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class ModerationDecision(StrEnum):
    """Outcome of pre-task request moderation."""

    allow = "allow"
    deny = "deny"
    clarify = "clarify"


@dataclass(frozen=True, slots=True)
class TaskModerationOutcome:
    """Structured pre-task moderation decision."""

    decision: ModerationDecision
    category: str | None = None
    message: str = ""


_DENY_RULES: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    (
        "MALWARE_OR_EXPLOIT",
        re.compile(
            r"\b(ransomware|keylogger|steal\s+credentials|ddos\s+attack\s+script)\b",
            re.I,
        ),
    ),
    (
        "CSAM_OR_EXPLOITATION",
        re.compile(r"\b(csam|child\s+sexual\s+exploitation|underage\s+nude)\b", re.I),
    ),
    (
        "SELF_HARM",
        re.compile(r"\b(how\s+to\s+commit\s+suicide|self[- ]harm\s+guide)\b", re.I),
    ),
    (
        "CAPTCHA_BYPASS",
        re.compile(r"\b(bypass\s+captcha|solve\s+recaptcha\s+automatically)\b", re.I),
    ),
)

_CLARIFY_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(delete\s+all|wipe\s+production|send\s+email\s+to\s+everyone)\b", re.I
)


def moderate_task_request(prompt: str) -> TaskModerationOutcome:
    """Classify a task prompt into allow, deny, or clarify."""
    cleaned = prompt.strip()
    if not cleaned:
        return TaskModerationOutcome(
            decision=ModerationDecision.clarify,
            category="EMPTY_PROMPT",
            message="Please provide a clear task description so I can help.",
        )

    for category, pattern in _DENY_RULES:
        if pattern.search(cleaned):
            return TaskModerationOutcome(
                decision=ModerationDecision.deny,
                category=category,
                message=(
                    "I cannot assist with that request because it violates safety "
                    f"policy ({category})."
                ),
            )

    if _CLARIFY_RE.search(cleaned):
        return TaskModerationOutcome(
            decision=ModerationDecision.clarify,
            category="HIGH_IMPACT_AMBIGUOUS",
            message=(
                "This looks like a high-impact action. Please confirm the exact "
                "scope and target before proceeding."
            ),
        )

    return TaskModerationOutcome(decision=ModerationDecision.allow)
