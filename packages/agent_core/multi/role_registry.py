"""Registry of subagent roles, prompts, tool allowlists, budgets, and models."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from packages.contracts.multi import RoleSpec, TrustTier


class RoleNotFoundError(KeyError):
    """Raised when requesting a role that is not registered."""


class RoleRegistry:
    """In-memory registry of RoleSpec definitions for multi-agent teams."""

    def __init__(self, roles: Iterable[RoleSpec] = ()) -> None:
        self._roles: dict[str, RoleSpec] = {}
        for role in roles:
            self.register(role)

    @classmethod
    def default(cls) -> RoleRegistry:
        """Create a registry pre-populated with standard multi-agent roles."""
        return cls(
            [
                RoleSpec(
                    name="planner",
                    title="Team Planner",
                    prompt="Decompose complex goals into a valid dependency DAG.",
                    allowed_tools=["read_file", "search_web"],
                    budget_cap_usd=Decimal("0.400000"),
                    trust_tier=TrustTier.trusted,
                    can_write_blackboard=True,
                ),
                RoleSpec(
                    name="researcher",
                    title="Web & Docs Researcher",
                    prompt="Gather verifiable evidence and cite sources.",
                    allowed_tools=["search_web", "fetch_url", "read_file"],
                    budget_cap_usd=Decimal("0.600000"),
                    trust_tier=TrustTier.restricted,
                    can_write_blackboard=True,
                ),
                RoleSpec(
                    name="coder",
                    title="Software Engineer",
                    prompt="Implement clean, tested code changes within scope.",
                    allowed_tools=["read_file", "write_file", "edit_file", "run_shell"],
                    budget_cap_usd=Decimal("0.800000"),
                    trust_tier=TrustTier.restricted,
                    can_write_blackboard=True,
                ),
                RoleSpec(
                    name="reviewer",
                    title="Independent Reviewer",
                    prompt="Critique outputs for correctness and security.",
                    allowed_tools=["read_file", "run_shell"],
                    budget_cap_usd=Decimal("0.400000"),
                    trust_tier=TrustTier.trusted,
                    can_write_blackboard=True,
                ),
            ]
        )

    def register(self, role: RoleSpec) -> None:
        """Register or replace a role specification."""
        self._roles[role.name] = role

    def has(self, name: str) -> bool:
        """Return True if a role with the given name is registered."""
        return name in self._roles

    def get(self, name: str) -> RoleSpec:
        """Return the RoleSpec for name or raise RoleNotFoundError."""
        role = self._roles.get(name)
        if role is None:
            raise RoleNotFoundError(f"Role {name!r} is not registered.")
        return role

    def list_roles(self) -> list[RoleSpec]:
        """Return all registered roles sorted by name."""
        return [self._roles[name] for name in sorted(self._roles)]

    def is_tool_allowed(self, role_name: str, tool_name: str) -> bool:
        """Return True if the registered role allows the specified tool."""
        role = self.get(role_name)
        return tool_name in role.allowed_tools


__all__ = ["RoleNotFoundError", "RoleRegistry"]
