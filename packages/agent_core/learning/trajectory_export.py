"""Consent-gated trajectory exporter with PII and secret scrubbing.

Callers: agent_core/learning/__init__.py.
Constraints: Refuses export when consent=False; scrubs API keys, JWTs, emails, IDs.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

_SCRUB_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("[REDACTED_KEY]", re.compile(r"\b(?:sk|pk|ghp|xoxb)-[A-Za-z0-9_-]{12,}\b")),
    ("[REDACTED_JWT]", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("[REDACTED_EMAIL]", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("[REDACTED_THAI_ID]", re.compile(r"\b\d-\d{4}-\d{5}-\d{2}-\d\b")),
)


class TrajectoryConsentError(PermissionError):
    """Raised when attempting to export trajectories without user consent."""


@dataclass(slots=True)
class ExportedTrajectory:
    """Scrubbed task trajectory safe for evals or prompt tuning."""

    task_id: str
    steps: list[dict[str, Any]] = field(default_factory=list)


def scrub_pii(text: str) -> str:
    """Replace sensitive tokens, emails, and IDs with redaction markers."""
    out = text
    for replacement, pattern in _SCRUB_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def _scrub_value(val: Any) -> Any:
    if isinstance(val, str):
        return scrub_pii(val)
    if isinstance(val, Mapping):
        return {str(k): _scrub_value(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_scrub_value(v) for v in val]
    return val


def export_trajectory(
    task_id: str,
    steps: Sequence[Mapping[str, Any]],
    *,
    consent: bool,
) -> ExportedTrajectory:
    """Export scrubbed steps for task_id only when consent is explicitly True."""
    if not consent:
        raise TrajectoryConsentError(
            "User consent is required to export task trajectories."
        )
    cleaned_steps = [_scrub_value(dict(step)) for step in steps]
    return ExportedTrajectory(task_id=task_id, steps=cleaned_steps)
