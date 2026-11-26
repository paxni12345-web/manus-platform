"""Abuse detection for rapid signups, free-credit farming, and connector spam.

Callers: Trust & safety sweep jobs and support triage queues.
Constraints: Deterministic rule evaluation returning actionable abuse signals.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class AbuseTelemetry:
    """Telemetry snapshot used to evaluate account abuse patterns."""

    subject_id: str
    signups_from_ip_24h: int = 0
    free_credits_consumed: Decimal = Decimal("0")
    free_credit_cap: Decimal = Decimal("100")
    connector_messages_per_min: int = 0
    bounce_or_spam_reports: int = 0


@dataclass(frozen=True, slots=True)
class AbuseDetectionResult:
    """Outcome of evaluating abuse heuristics."""

    subject_id: str
    flagged: bool
    severity: str
    signals: tuple[str, ...]


def detect_abuse(telemetry: AbuseTelemetry) -> AbuseDetectionResult:
    """Evaluate telemetry for signup bursts, free-credit abuse, and connector spam."""
    signals: list[str] = []

    if telemetry.signups_from_ip_24h >= 5:
        signals.append("rapid_multi_signup")
    if (
        telemetry.free_credit_cap > Decimal("0")
        and telemetry.free_credits_consumed > telemetry.free_credit_cap
    ):
        signals.append("free_credit_overuse")
    if (
        telemetry.connector_messages_per_min >= 60
        or telemetry.bounce_or_spam_reports >= 3
    ):
        signals.append("connector_spam")

    severity = "none"
    if len(signals) >= 2:
        severity = "high"
    elif len(signals) == 1:
        severity = "medium"

    return AbuseDetectionResult(
        subject_id=telemetry.subject_id,
        flagged=bool(signals),
        severity=severity,
        signals=tuple(signals),
    )


__all__ = ["AbuseDetectionResult", "AbuseTelemetry", "detect_abuse"]
