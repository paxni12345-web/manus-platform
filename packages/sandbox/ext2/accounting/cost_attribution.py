"""Cost attribution per task, branch (including cancelled), and user."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.common import Money
from packages.sandbox.ext2.accounting.usage_meter import UsageSummary


@dataclass(frozen=True, slots=True)
class CostRates:
    """Unit prices for sandbox resource consumption."""

    cpu_core_second_usd: Decimal = Decimal("0.000010")
    memory_gb_second_usd: Decimal = Decimal("0.000005")
    disk_gb_second_usd: Decimal = Decimal("0.000001")
    gpu_second_usd: Decimal = Decimal("0.000300")
    network_mb_usd: Decimal = Decimal("0.000100")


@dataclass(frozen=True, slots=True)
class CostRecord:
    """Attributed sandbox cost for a task/branch/user."""

    sandbox_id: str
    task_id: str
    user_id: str
    branch_id: str | None
    cancelled: bool
    cost_usd: Money


class CostAttributionLedger:
    """Attribute sandbox usage costs across tasks, branches, and users."""

    def __init__(self, rates: CostRates | None = None) -> None:
        self.rates = rates or CostRates()
        self._records: list[CostRecord] = []

    def attribute(
        self,
        summary: UsageSummary,
        *,
        task_id: str,
        user_id: str,
        branch_id: str | None = None,
        cancelled: bool = False,
    ) -> CostRecord:
        """Compute and record cost strictly from actual usage (even if cancelled)."""
        raw_cost = (
            Decimal(str(summary.cpu_core_seconds)) * self.rates.cpu_core_second_usd
            + Decimal(str(summary.memory_gb_seconds)) * self.rates.memory_gb_second_usd
            + Decimal(str(summary.disk_gb_seconds)) * self.rates.disk_gb_second_usd
            + Decimal(str(summary.gpu_seconds)) * self.rates.gpu_second_usd
            + Decimal(str(summary.network_mb)) * self.rates.network_mb_usd
        ).quantize(Decimal("0.000001"))

        record = CostRecord(
            sandbox_id=summary.sandbox_id,
            task_id=task_id,
            user_id=user_id,
            branch_id=branch_id,
            cancelled=cancelled,
            cost_usd=raw_cost,
        )
        self._records.append(record)
        return record

    def total_for_task(self, task_id: str) -> Money:
        return sum(
            (r.cost_usd for r in self._records if r.task_id == task_id),
            Decimal("0.000000"),
        )

    def total_for_branch(self, branch_id: str) -> Money:
        return sum(
            (r.cost_usd for r in self._records if r.branch_id == branch_id),
            Decimal("0.000000"),
        )

    def total_for_user(self, user_id: str) -> Money:
        return sum(
            (r.cost_usd for r in self._records if r.user_id == user_id),
            Decimal("0.000000"),
        )
