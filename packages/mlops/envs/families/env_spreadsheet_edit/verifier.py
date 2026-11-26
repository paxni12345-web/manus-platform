"""Deterministic verifier for RL environment `env_spreadsheet_edit`."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class EnvSpreadsheetEditVerifier:
    """Stateless deterministic reward verifier for `env_spreadsheet_edit`."""

    family: str = "env_spreadsheet_edit"

    def verify(self, state: Mapping[str, Any]) -> tuple[bool, float]:
        """Return `(passed, reward)` strictly from synthetic episode state."""
        passed = bool(state.get("completed")) and not bool(
            state.get("policy_violation")
        )
        reward = 1.0 if passed else 0.0
        return passed, reward


__all__ = ["EnvSpreadsheetEditVerifier"]
