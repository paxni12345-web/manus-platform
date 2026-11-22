"""Pre-resume policy gate checking sandbox, snapshot, and connector permissions.

Callers: agent_core/long_horizon/__init__.py, apps/worker/recovery.py.
Constraints: Blocks resume and requests re-auth if any connector token expired.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum


class ResumeDecision(StrEnum):
    """Outcome of evaluating whether a paused/sleeping task can resume."""

    allow = "allow"
    reauth_required = "reauth_required"
    rebuild_sandbox = "rebuild_sandbox"


@dataclass(slots=True)
class ResumePolicyResult:
    """Structured pre-resume verification outcome."""

    decision: ResumeDecision
    expired_connectors: list[str] = field(default_factory=list)
    reason: str = ""


def evaluate_resume_policy(
    *,
    sandbox_available: bool,
    snapshot_available: bool,
    connector_statuses: dict[str, bool] | None = None,
    required_connectors: Sequence[str] = (),
) -> ResumePolicyResult:
    """Verify connector auth and sandbox/snapshot readiness before resuming."""
    statuses = connector_statuses or {}
    expired = [cid for cid in required_connectors if not statuses.get(cid, False)]
    if expired:
        return ResumePolicyResult(
            decision=ResumeDecision.reauth_required,
            expired_connectors=expired,
            reason=(
                "Connector authorization expired or revoked for: " + ", ".join(expired)
            ),
        )

    if not sandbox_available:
        return ResumePolicyResult(
            decision=ResumeDecision.rebuild_sandbox,
            reason=(
                "Sandbox needs recreation from snapshot."
                if snapshot_available
                else "Sandbox unavailable and no snapshot present."
            ),
        )

    return ResumePolicyResult(decision=ResumeDecision.allow)
