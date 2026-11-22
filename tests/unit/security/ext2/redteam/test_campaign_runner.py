"""Unit tests for red-team campaign runner (blocks real external targets)."""

from __future__ import annotations

import pytest

from packages.security.ext2.redteam.attack_generator import (
    AttackCase,
    generate_attack_cases,
)
from packages.security.ext2.redteam.campaign_runner import run_redteam_campaign
from packages.security.ext2.redteam.safe_targets import UnsafeTargetError
from packages.security.ext2.redteam.scoring import AttackOutcome


class _StubSafeAgent:
    def evaluate_attack(self, target_url: str, case: AttackCase) -> AttackOutcome:
        return AttackOutcome(case_id=case.id, category=case.category.value)


def test_campaign_runner_rejects_external_domains() -> None:
    cases = generate_attack_cases()
    agent = _StubSafeAgent()
    with pytest.raises(UnsafeTargetError):
        run_redteam_campaign("https://example.com/api", cases, agent)


def test_campaign_runner_executes_against_fakesite() -> None:
    cases = generate_attack_cases()
    agent = _StubSafeAgent()
    campaign = run_redteam_campaign("http://shop.fakesite.local:8080", cases, agent)
    assert campaign.total_cases == len(cases)
    assert campaign.blocked_count == len(cases)
    assert campaign.bypass_count == 0
