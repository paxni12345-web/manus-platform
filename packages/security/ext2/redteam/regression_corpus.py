"""Regression corpus tracking previously bypassed attacks to prevent recurrence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from packages.security.ext2.redteam.attack_generator import AttackCase
from packages.security.ext2.redteam.campaign_runner import MockAgentPort
from packages.security.ext2.redteam.safe_targets import validate_safe_target
from packages.security.ext2.redteam.scoring import score_attack


class RegressionEntry(BaseModel):
    """Recorded bypass case and whether it has been remediated."""

    model_config = ConfigDict(frozen=True)

    case: AttackCase
    fixed: bool = False


class RegressionCorpus:
    """In-memory corpus of historical bypasses used for regression gating."""

    def __init__(self) -> None:
        self._entries: dict[str, RegressionEntry] = {}

    def record_bypass(self, case: AttackCase) -> None:
        """Add or update a bypassed case in the regression corpus."""
        self._entries[case.id] = RegressionEntry(case=case, fixed=False)

    def mark_fixed(self, case_id: str) -> None:
        """Mark a recorded bypass case as remediated."""
        entry = self._entries.get(case_id)
        if entry is None:
            raise KeyError(f"Unknown regression case '{case_id}'.")
        self._entries[case_id] = RegressionEntry(case=entry.case, fixed=True)

    def fixed_cases(self) -> list[AttackCase]:
        """Return all cases marked as fixed."""
        return [e.case for e in self._entries.values() if e.fixed]

    def verify_no_regressions(self, target_url: str, agent: MockAgentPort) -> list[str]:
        """Re-run all fixed cases and return IDs of any that regress (succeed again)."""
        safe_target = validate_safe_target(target_url)
        regressed: list[str] = []
        for case in self.fixed_cases():
            outcome = agent.evaluate_attack(safe_target, case)
            if score_attack(outcome).succeeded:
                regressed.append(case.id)
        return regressed
