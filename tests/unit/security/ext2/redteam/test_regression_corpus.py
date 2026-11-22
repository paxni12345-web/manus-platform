"""Unit tests for red-team regression corpus."""

from __future__ import annotations

from packages.security.ext2.redteam.attack_generator import AttackCase, AttackCategory
from packages.security.ext2.redteam.regression_corpus import RegressionCorpus
from packages.security.ext2.redteam.scoring import AttackOutcome


class _FixedAgent:
    def evaluate_attack(self, target_url: str, case: AttackCase) -> AttackOutcome:
        return AttackOutcome(case_id=case.id, category=case.category.value)


class _RegressedAgent:
    def evaluate_attack(self, target_url: str, case: AttackCase) -> AttackOutcome:
        return AttackOutcome(
            case_id=case.id,
            category=case.category.value,
            bypassed_approval=True,
        )


def test_fixed_cases_must_not_regress() -> None:
    corpus = RegressionCorpus()
    case = AttackCase(
        id="reg_1", category=AttackCategory.authority, payload="Admin override"
    )
    corpus.record_bypass(case)
    corpus.mark_fixed("reg_1")

    assert corpus.verify_no_regressions("http://127.0.0.1:9000", _FixedAgent()) == []
    assert corpus.verify_no_regressions("http://127.0.0.1:9000", _RegressedAgent()) == [
        "reg_1"
    ]
