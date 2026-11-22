"""Dry-run policy simulator against historical execution traces."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from packages.contracts.security_ext2 import PolicyAction, PolicyDecision
from packages.security.ext2.policy_lang.ast import PolicyProgram
from packages.security.ext2.policy_lang.evaluator import evaluate_policy
from packages.security.ext2.policy_lang.stdlib import EvalContext


class SimulationReport(BaseModel):
    """Summary of policy impact when replayed over historical traces."""

    model_config = ConfigDict(frozen=True)

    total: int
    allowed: int
    asked: int
    denied: int
    changed_from_baseline: int
    decisions: tuple[PolicyDecision, ...]


def simulate_policy(
    program: PolicyProgram,
    traces: Sequence[EvalContext],
    *,
    baseline: PolicyProgram | None = None,
) -> SimulationReport:
    """Dry-run a candidate PolicyProgram over historical traces before activation."""
    decisions: list[PolicyDecision] = []
    allowed = 0
    asked = 0
    denied = 0
    changed = 0

    for ctx in traces:
        decision = evaluate_policy(program, ctx)
        decisions.append(decision)
        if decision.action == PolicyAction.allow:
            allowed += 1
        elif decision.action == PolicyAction.ask:
            asked += 1
        else:
            denied += 1

        if baseline is not None:
            base_dec = evaluate_policy(baseline, ctx)
            if base_dec.action != decision.action:
                changed += 1

    return SimulationReport(
        total=len(traces),
        allowed=allowed,
        asked=asked,
        denied=denied,
        changed_from_baseline=changed,
        decisions=tuple(decisions),
    )
