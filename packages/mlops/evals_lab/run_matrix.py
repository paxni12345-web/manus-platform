"""Parallel benchmark x model x config matrix runner with strict budget cap."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class MatrixCell:
    benchmark: str
    model: str
    config_name: str
    estimated_cost_usd: Decimal


@dataclass(frozen=True, slots=True)
class MatrixCellResult:
    cell: MatrixCell
    score: float
    actual_cost_usd: Decimal
    passed: bool


@dataclass(frozen=True, slots=True)
class MatrixReport:
    results: tuple[MatrixCellResult, ...]
    skipped_cells: tuple[MatrixCell, ...]
    total_cost_usd: Decimal
    budget_usd: Decimal
    budget_exhausted: bool


CellExecutorFn = Callable[[MatrixCell], MatrixCellResult]


class RunMatrixExecutor:
    """Executes benchmark x model x config cells in parallel under a hard budget."""

    def __init__(self, budget_usd: Decimal, max_workers: int = 4) -> None:
        if budget_usd <= Decimal(0):
            raise ValueError("budget_usd must be positive")
        self.budget_usd = budget_usd
        self.max_workers = max(1, max_workers)

    def run(self, cells: list[MatrixCell], executor_fn: CellExecutorFn) -> MatrixReport:
        approved: list[MatrixCell] = []
        skipped: list[MatrixCell] = []
        reserved = Decimal(0)
        budget_exhausted = False

        for cell in cells:
            if reserved + cell.estimated_cost_usd > self.budget_usd:
                budget_exhausted = True
                skipped.append(cell)
                continue
            reserved += cell.estimated_cost_usd
            approved.append(cell)

        results: list[MatrixCellResult] = []
        if approved:
            with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
                results = list(pool.map(executor_fn, approved))

        total_cost = sum((r.actual_cost_usd for r in results), start=Decimal(0))
        return MatrixReport(
            results=tuple(results),
            skipped_cells=tuple(skipped),
            total_cost_usd=total_cost,
            budget_usd=self.budget_usd,
            budget_exhausted=budget_exhausted,
        )
