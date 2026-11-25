"""Separation of duties (SoD) enforcement across conflicting workflow actions."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class SodViolationError(PermissionError):
    """Raised when a single actor attempts two mutually exclusive actions."""


class SodRule(BaseModel):
    """Rule forbidding one actor from performing both action_a and action_b."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    action_a: str
    action_b: str
    description: str = ""


class SeparationOfDutiesEnforcer:
    """Blocks a single actor from executing conflicting actions on the same target."""

    def __init__(self, rules: list[SodRule] | None = None) -> None:
        self._rules: list[SodRule] = list(rules or [])
        self._history: dict[tuple[str, str], dict[str, set[str]]] = {}

    def add_rule(self, rule: SodRule) -> None:
        """Register a separation-of-duties rule."""
        self._rules.append(rule)

    def enforce_action(
        self,
        org_id: str,
        subject_id: str,
        actor_id: str,
        action: str,
    ) -> None:
        """Verify actor_id has not performed a conflicting action on subject_id."""
        key = (org_id, subject_id)
        actor_actions = self._history.setdefault(key, {}).setdefault(actor_id, set())

        for rule in self._rules:
            if action == rule.action_a and rule.action_b in actor_actions:
                raise SodViolationError(
                    f"SoD rule {rule.rule_id!r} violated: actor {actor_id!r} "
                    f"cannot perform {action!r} after {rule.action_b!r}"
                )
            if action == rule.action_b and rule.action_a in actor_actions:
                raise SodViolationError(
                    f"SoD rule {rule.rule_id!r} violated: actor {actor_id!r} "
                    f"cannot perform {action!r} after {rule.action_a!r}"
                )

        actor_actions.add(action)
