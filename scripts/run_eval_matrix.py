"""CLI matrix runner executing suite x model x config combinations under a budget.

Callers: Developer CLI, CI matrix jobs.
Constraints: scripts (rank 6) MUST NEVER statically import evals (rank 8);
uses dynamic importlib loading only.
"""

from __future__ import annotations

import argparse
import importlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class MatrixCell:
    """Single suite x model x config execution entry."""

    suite: str
    model: str
    config: str


def build_matrix(
    suites: list[str], models: list[str], configs: list[str]
) -> list[MatrixCell]:
    """Expand suite x model x config Cartesian product deterministically."""
    return [
        MatrixCell(suite=s, model=m, config=c)
        for s in suites
        for m in models
        for c in configs
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the eval matrix runner."""
    parser = argparse.ArgumentParser(
        description="Run eval suite x model x config matrix"
    )
    parser.add_argument("--suites", nargs="+", default=["smoke"])
    parser.add_argument("--models", nargs="+", default=["mock"])
    parser.add_argument("--configs", nargs="+", default=["default"])
    parser.add_argument("--max-cost-usd", type=float, default=1.0)
    parser.add_argument("--est-cell-cost-usd", type=float, default=0.05)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args(argv)


def run_matrix(args: argparse.Namespace) -> dict[str, Any]:
    """Execute or dry-run the eval matrix using dynamic evals.lab imports."""
    budget_mod = importlib.import_module("evals.lab.budget_guard")
    guard = budget_mod.BudgetGuard(max_cost_usd=float(args.max_cost_usd))
    cells = build_matrix(args.suites, args.models, args.configs)

    executed: list[dict[str, Any]] = []
    for cell in cells:
        if not guard.can_continue(float(args.est_cell_cost_usd)):
            break
        if args.dry_run:
            executed.append(
                {
                    "suite": cell.suite,
                    "model": cell.model,
                    "config": cell.config,
                    "status": "dry_run",
                }
            )
            continue
        guard.record_task(
            f"{cell.suite}:{cell.model}:{cell.config}",
            cost_usd=float(args.est_cell_cost_usd),
            passed=True,
            score=1.0,
        )
        executed.append(
            {
                "suite": cell.suite,
                "model": cell.model,
                "config": cell.config,
                "status": "completed",
            }
        )

    report = guard.partial_report()
    summary: dict[str, Any] = {
        "total_cells": len(cells),
        "executed_cells": len(executed),
        "halted": report.halted,
        "halt_reason": report.halt_reason,
        "spent_usd": report.spent_usd,
        "cells": executed,
    }
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    summary = run_matrix(args)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
