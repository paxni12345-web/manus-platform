"""Subagent spawn policy enforcing depth/width/total caps and tool subsetting."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from packages.contracts.multi import TeamSpec


class SpawnPolicyViolation(PermissionError):
    """Raised when a subagent spawn violates depth, width, total, or tool rules."""


@dataclass(frozen=True, slots=True)
class SpawnRequest:
    """Parameters describing a proposed subagent spawn."""

    caller_agent_id: str
    caller_tools: frozenset[str]
    requested_tools: frozenset[str]
    depth: int
    current_width: int
    current_total_agents: int


class SpawnPolicy:
    """Enforces least-privilege tool inheritance and team tree size limits."""

    def __init__(
        self,
        *,
        max_depth: int = 2,
        max_width: int = 5,
        max_total_agents: int = 12,
    ) -> None:
        self.max_depth = max_depth
        self.max_width = max_width
        self.max_total_agents = max_total_agents

    @classmethod
    def from_team(cls, team: TeamSpec) -> SpawnPolicy:
        """Construct a SpawnPolicy using limits from a TeamSpec."""
        return cls(
            max_depth=team.max_depth,
            max_width=team.max_width,
            max_total_agents=team.max_total_agents,
        )

    def validate_spawn(self, req: SpawnRequest) -> list[str]:
        """Validate spawn limits and tool subsetting; return sorted allowed tools."""
        if req.depth > self.max_depth:
            raise SpawnPolicyViolation(
                f"Spawn depth {req.depth} exceeds max_depth {self.max_depth}."
            )
        if req.current_width + 1 > self.max_width:
            raise SpawnPolicyViolation(
                f"Width {req.current_width + 1} exceeds max_width {self.max_width}."
            )
        if req.current_total_agents + 1 > self.max_total_agents:
            raise SpawnPolicyViolation(
                f"Total agents {req.current_total_agents + 1} exceeds "
                f"max_total_agents {self.max_total_agents}."
            )
        disallowed = req.requested_tools - req.caller_tools
        if disallowed:
            raise SpawnPolicyViolation(
                f"Subagent cannot request tools outside caller allowlist: "
                f"{sorted(disallowed)}."
            )
        return sorted(req.requested_tools)

    @staticmethod
    def intersect_tools(
        caller_tools: Iterable[str],
        role_tools: Iterable[str],
    ) -> list[str]:
        """Return the least-privilege intersection of caller and role tools."""
        return sorted(set(caller_tools) & set(role_tools))


__all__ = ["SpawnPolicy", "SpawnPolicyViolation", "SpawnRequest"]
