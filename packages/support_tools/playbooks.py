"""Actionable incident & support playbooks linked to real support_tools operations.

Callers: On-call support engineers and incident response console.
Constraints: Links only to real modules/functions in packages.support_tools / billing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class PlaybookStep:
    """Single actionable step referencing a real platform tool symbol."""

    order: int
    title: str
    instruction: str
    tool_ref: str


@dataclass(frozen=True, slots=True)
class SupportPlaybook:
    """Structured runbook for a common operational incident."""

    slug: str
    title: str
    severity: str
    steps: tuple[PlaybookStep, ...]


PLAYBOOKS: Final[dict[str, SupportPlaybook]] = {
    "leaked-api-key": SupportPlaybook(
        slug="leaked-api-key",
        title="Leaked API Key or Credential Exposure",
        severity="critical",
        steps=(
            PlaybookStep(
                1,
                "Ban compromised IP or account if actively abused",
                "Add temporary ban entry while rotating credentials.",
                "packages.support_tools.ban_lists:BanListService.ban",
            ),
            PlaybookStep(
                2,
                "Inspect recent timeline events without viewing private content",
                "Verify unauthorized logins or task bursts.",
                "packages.support_tools.user_timeline:build_user_timeline",
            ),
            PlaybookStep(
                3,
                "Publish customer advisory if widespread",
                "Draft and get peer approval before publishing incident notice.",
                "packages.support_tools.incident_comms:IncidentCommsService.create_draft",
            ),
        ),
    ),
    "cost-spike": SupportPlaybook(
        slug="cost-spike",
        title="Customer Credit or Billing Cost Spike",
        severity="high",
        steps=(
            PlaybookStep(
                1,
                "Evaluate billing fraud signals",
                "Check top-up velocity and anomalous credit burn multiplier.",
                "packages.billing.fraud_signals:evaluate_fraud_signals",
            ),
            PlaybookStep(
                2,
                "Inspect failed or runaway task costs",
                "Review tool call costs with default content redaction.",
                "packages.support_tools.task_inspector:inspect_failed_task",
            ),
            PlaybookStep(
                3,
                "Issue goodwill credit or refund within cap",
                "Submit adjustment; amounts above cap route to second approver.",
                "packages.support_tools.refund_tools:SupportRefundService.request_adjustment",
            ),
        ),
    ),
    "queue-bottleneck": SupportPlaybook(
        slug="queue-bottleneck",
        title="Worker Queue Bottleneck & Degraded Throughput",
        severity="high",
        steps=(
            PlaybookStep(
                1,
                "Activate feature flag kill switch for heavy optional feature",
                "Disable non-critical feature cohort with explicit reason.",
                "packages.support_tools.feature_flag_ops:FeatureFlagOpsService.set_flag",
            ),
            PlaybookStep(
                2,
                "Notify affected customers on status page",
                "Create draft and obtain second-engineer approval.",
                "packages.support_tools.incident_comms:IncidentCommsService.publish",
            ),
        ),
    ),
}


def get_playbook(slug: str) -> SupportPlaybook | None:
    """Return a support playbook by slug if registered."""
    return PLAYBOOKS.get(slug.strip().lower())


def list_playbooks() -> tuple[SupportPlaybook, ...]:
    """Return all registered support playbooks."""
    return tuple(PLAYBOOKS.values())


__all__ = [
    "PLAYBOOKS",
    "PlaybookStep",
    "SupportPlaybook",
    "get_playbook",
    "list_playbooks",
]
