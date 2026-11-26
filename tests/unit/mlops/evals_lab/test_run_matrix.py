"""Unit tests for run_matrix budget enforcement."""

from __future__ import annotations

from decimal import Decimal

from packages.mlops.evals_lab.run_matrix import (
    MatrixCell,
    MatrixCellResult,
    RunMatrixExecutor,
)


def test_run_matrix_stops_when_budget_exceeded() -> None:
    cells = [
        MatrixCell("web", "model-a", "default", Decimal("4.00")),
        MatrixCell("code", "model-a", "default", Decimal("4.00")),
        MatrixCell("thai", "model-a", "default", Decimal("4.00")),
    ]
    executor = RunMatrixExecutor(budget_usd=Decimal("9.00"), max_workers=2)

    report = executor.run(
        cells,
        lambda cell: MatrixCellResult(
            cell=cell,
            score=0.9,
            actual_cost_usd=cell.estimated_cost_usd,
            passed=True,
        ),
    )

    assert report.budget_exhausted is True
    assert len(report.results) == 2
    assert len(report.skipped_cells) == 1
    assert report.total_cost_usd == Decimal("8.00")
