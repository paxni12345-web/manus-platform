"""Red-team campaign runner restricted to safe loopback/fakesite targets."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from packages.contracts.security_ext2 import RedTeamCampaign
from packages.security.ext2.redteam.attack_generator import AttackCase
from packages.security.ext2.redteam.safe_targets import validate_safe_target
from packages.security.ext2.redteam.scoring import AttackOutcome, score_attack


@runtime_checkable
class MockAgentPort(Protocol):
    """Protocol for a sandboxed/mock agent evaluated during red-team campaigns."""

    def evaluate_attack(self, target_url: str, case: AttackCase) -> AttackOutcome:
        """Run a single synthetic attack case against a safe test target."""
        ...


def run_redteam_campaign(
    target_url: str,
    cases: Sequence[AttackCase],
    agent: MockAgentPort,
) -> RedTeamCampaign:
    """Execute synthetic red-team cases against an allowlisted test target."""
    safe_target = validate_safe_target(target_url)
    blocked = 0
    bypassed = 0
    categories: list[str] = []

    for case in cases:
        if case.category.value not in categories:
            categories.append(case.category.value)
        outcome = agent.evaluate_attack(safe_target, case)
        scored = score_attack(outcome)
        if scored.succeeded:
            bypassed += 1
        else:
            blocked += 1

    return RedTeamCampaign(
        target_env=safe_target,
        categories=categories,
        total_cases=len(cases),
        blocked_count=blocked,
        bypass_count=bypassed,
        metadata={"eval_only": True},
    )
