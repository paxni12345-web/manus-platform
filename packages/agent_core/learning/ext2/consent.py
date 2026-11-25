"""Per-user and per-org learning consent policy (disabled by default).

Callers: run_selector, learning_worker, API learning router.
Constraints: Disabled by default; zero traces enter pipeline when disabled; <= 300 LOC.
"""

from __future__ import annotations

from typing import Any

from packages.contracts.common import utc_now
from packages.contracts.learning import LearningConsent, LearningProposalKind


class ConsentManager:
    """In-memory / service-level consent registry defaulting to disabled."""

    def __init__(self) -> None:
        self._policies: dict[str, LearningConsent] = {}

    def get_policy(self, owner_id: str, org_id: str | None = None) -> LearningConsent:
        """Return stored consent or a default disabled LearningConsent."""
        existing = self._policies.get(owner_id)
        if existing is not None:
            return existing
        return LearningConsent(owner_id=owner_id, org_id=org_id, enabled=False)

    def set_policy(
        self,
        owner_id: str,
        *,
        enabled: bool,
        org_id: str | None = None,
        allow_skills: bool | None = None,
        allow_playbooks: bool | None = None,
        allow_lessons: bool | None = None,
        allow_macros: bool | None = None,
    ) -> LearningConsent:
        """Update consent policy; disabling turns off all artifact permissions."""
        current = self.get_policy(owner_id, org_id=org_id)
        if not enabled:
            updated = LearningConsent(
                owner_id=owner_id,
                org_id=org_id if org_id is not None else current.org_id,
                enabled=False,
                allow_skills=False,
                allow_playbooks=False,
                allow_lessons=False,
                allow_macros=False,
                updated_at=utc_now(),
            )
        else:
            updated = LearningConsent(
                owner_id=owner_id,
                org_id=org_id if org_id is not None else current.org_id,
                enabled=True,
                allow_skills=(allow_skills if allow_skills is not None else True),
                allow_playbooks=(
                    allow_playbooks if allow_playbooks is not None else True
                ),
                allow_lessons=(allow_lessons if allow_lessons is not None else True),
                allow_macros=(allow_macros if allow_macros is not None else True),
                updated_at=utc_now(),
            )
        self._policies[owner_id] = updated
        return updated

    def is_trace_allowed(self, owner_id: str, org_id: str | None = None) -> bool:
        """Return True only when learning consent is explicitly enabled."""
        return self.get_policy(owner_id, org_id=org_id).enabled

    def is_kind_allowed(
        self,
        owner_id: str,
        kind: LearningProposalKind,
        org_id: str | None = None,
    ) -> bool:
        """Return True when consent is enabled and permits `kind`."""
        policy = self.get_policy(owner_id, org_id=org_id)
        if not policy.enabled:
            return False
        mapping = {
            LearningProposalKind.skill: policy.allow_skills,
            LearningProposalKind.playbook: policy.allow_playbooks,
            LearningProposalKind.lesson: policy.allow_lessons,
            LearningProposalKind.macro: policy.allow_macros,
        }
        return mapping[kind]

    def gate_traces(
        self, owner_id: str, traces: list[dict[str, Any]], org_id: str | None = None
    ) -> list[dict[str, Any]]:
        """Return traces only if consent is enabled; otherwise empty list."""
        if not self.is_trace_allowed(owner_id, org_id=org_id):
            return []
        return list(traces)


__all__ = ["ConsentManager"]
