"""Per-agent and per-role cost and token attribution ledger."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class AgentCostRecord:
    """Single cost/token usage entry attributed to an agent and role."""

    agent_id: str
    role: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


@dataclass(frozen=True, slots=True)
class RoleCostSummary:
    """Aggregated token and USD cost for a role."""

    role: str
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


class CostAttributionLedger:
    """Tracks token and USD spend per agent and role, reconciling with task total."""

    def __init__(self) -> None:
        self._records: list[AgentCostRecord] = []

    def record(
        self,
        *,
        agent_id: str,
        role: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: Decimal,
    ) -> AgentCostRecord:
        """Record a usage entry for an agent."""
        if cost_usd < Decimal("0"):
            raise ValueError("cost_usd must be non-negative.")
        entry = AgentCostRecord(
            agent_id=agent_id,
            role=role,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
        )
        self._records.append(entry)
        return entry

    def total_cost_usd(self) -> Decimal:
        """Return total USD cost across all recorded agents."""
        return sum((r.cost_usd for r in self._records), Decimal("0"))

    def by_agent(self) -> dict[str, Decimal]:
        """Return total USD cost keyed by agent_id."""
        totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        for rec in self._records:
            totals[rec.agent_id] += rec.cost_usd
        return dict(totals)

    def by_role(self) -> dict[str, RoleCostSummary]:
        """Return aggregated token and USD totals keyed by role."""
        in_tok: dict[str, int] = defaultdict(int)
        out_tok: dict[str, int] = defaultdict(int)
        costs: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        for rec in self._records:
            in_tok[rec.role] += rec.input_tokens
            out_tok[rec.role] += rec.output_tokens
            costs[rec.role] += rec.cost_usd
        return {
            role: RoleCostSummary(
                role=role,
                input_tokens=in_tok[role],
                output_tokens=out_tok[role],
                cost_usd=costs[role],
            )
            for role in costs
        }

    def matches_task_total(self, task_total_usd: Decimal) -> bool:
        """Return True if the sum of attributed agent costs equals task_total_usd."""
        return self.total_cost_usd() == task_total_usd


__all__ = ["AgentCostRecord", "CostAttributionLedger", "RoleCostSummary"]
