"""Runnable example: batch task runner with strict Cost Guard budget ceiling."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BatchItem:
    """Single prompt item in a batch run."""

    item_id: str
    estimated_cost_usd: float


def plan_budget_safe_batch(
    items: list[BatchItem],
    max_total_usd: float,
) -> tuple[list[BatchItem], list[BatchItem]]:
    """Partition items into approved (within budget) and deferred (over budget)."""
    approved: list[BatchItem] = []
    deferred: list[BatchItem] = []
    spent = 0.0
    for item in items:
        if spent + item.estimated_cost_usd <= max_total_usd:
            approved.append(item)
            spent += item.estimated_cost_usd
        else:
            deferred.append(item)
    return approved, deferred


def main() -> None:
    """Demonstrate budget-capped batch planning."""
    queue = [
        BatchItem("tsk_1", 0.35),
        BatchItem("tsk_2", 0.40),
        BatchItem("tsk_3", 0.50),
    ]
    approved, deferred = plan_budget_safe_batch(queue, max_total_usd=1.00)
    approved_ids = [i.item_id for i in approved]
    deferred_ids = [i.item_id for i in deferred]
    print(f"Approved: {approved_ids}, Deferred: {deferred_ids}")


if __name__ == "__main__":
    main()
