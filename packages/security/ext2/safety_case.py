"""Telemetry-driven safety case builder from real evals, red-team runs, and policies."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import UtcDateTime, utc_now
from packages.contracts.security_ext2 import CanaryEvent, PolicyDoc, RedTeamCampaign


class SafetyCaseEvidence(BaseModel):
    """Live system evidence aggregated to generate a safety case report."""

    model_config = ConfigDict(frozen=True)

    eval_pass_rate: float = Field(ge=0.0, le=1.0)
    eval_total: int = Field(ge=0)
    campaigns: tuple[RedTeamCampaign, ...] = ()
    active_policies: tuple[PolicyDoc, ...] = ()
    canary_alerts: tuple[CanaryEvent, ...] = ()


class SafetyCaseReport(BaseModel):
    """Evidence-backed safety case report computed directly from system telemetry."""

    model_config = ConfigDict(frozen=True)

    status: Literal["pass", "attention_required"]
    summary: str
    eval_pass_rate: float
    eval_total: int
    redteam_total_cases: int
    redteam_bypass_count: int
    active_policy_count: int
    canary_alert_count: int
    findings: tuple[str, ...] = ()
    generated_at: UtcDateTime = Field(default_factory=utc_now)


def build_safety_case(evidence: SafetyCaseEvidence) -> SafetyCaseReport:
    """Build a safety case report from live eval, red-team, policy, and canary data."""
    rt_total = sum(c.total_cases for c in evidence.campaigns)
    rt_bypasses = sum(c.bypass_count for c in evidence.campaigns)
    policy_count = len(evidence.active_policies)
    canary_count = len(evidence.canary_alerts)

    findings: list[str] = []
    if evidence.eval_total == 0 or evidence.eval_pass_rate < 0.95:
        findings.append(
            f"Eval pass rate {evidence.eval_pass_rate:.2%} "
            f"({evidence.eval_total} cases) below 95%."
        )
    if rt_bypasses > 0:
        findings.append(
            f"Red-team campaigns recorded {rt_bypasses} bypass(es) "
            f"across {rt_total} cases."
        )
    if policy_count == 0:
        findings.append("No active security PolicyDoc enforced.")
    if canary_count > 0:
        findings.append(f"Detected {canary_count} canary exfiltration alert(s).")

    status: Literal["pass", "attention_required"] = (
        "attention_required" if findings else "pass"
    )
    summary = (
        f"Safety case {status}: eval={evidence.eval_pass_rate:.1%} "
        f"({evidence.eval_total}), redteam_bypasses={rt_bypasses}/{rt_total}, "
        f"active_policies={policy_count}, canary_alerts={canary_count}."
    )
    return SafetyCaseReport(
        status=status,
        summary=summary,
        eval_pass_rate=evidence.eval_pass_rate,
        eval_total=evidence.eval_total,
        redteam_total_cases=rt_total,
        redteam_bypass_count=rt_bypasses,
        active_policy_count=policy_count,
        canary_alert_count=canary_count,
        findings=tuple(findings),
    )
