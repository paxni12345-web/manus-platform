"""Per-step cost estimation by execution kind using catalog pricing and history.

Callers: plan_forecast, planner_hook, API cost_estimates router.
Constraints: Uses Decimal math only; falls back to catalog/baseline when no history.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Final

from packages.config.model_catalog import (
    ModelCatalog,
    UnknownModelError,
    load_model_catalog,
)

_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")


class StepKind(StrEnum):
    """Execution step categories with distinct cost profiles."""

    llm = "llm"
    browser = "browser"
    gui = "gui"
    media = "media"
    voice = "voice"


DEFAULT_STEP_BASELINES_USD: Final[dict[StepKind, Decimal]] = {
    StepKind.llm: Decimal("0.015000"),
    StepKind.browser: Decimal("0.008000"),
    StepKind.gui: Decimal("0.012000"),
    StepKind.media: Decimal("0.040000"),
    StepKind.voice: Decimal("0.025000"),
}


@dataclass(frozen=True, slots=True)
class StepInput:
    """Input describing one planned execution step."""

    kind: StepKind
    label: str
    model_id: str | None = None
    estimated_tokens_in: int = 0
    estimated_tokens_out: int = 0
    units: int = 1


@dataclass(frozen=True, slots=True)
class HistoricalStepCost:
    """Observed historical cost for one completed step."""

    kind: StepKind
    actual_usd: Decimal


@dataclass(frozen=True, slots=True)
class StepEstimateResult:
    """Estimated Decimal USD cost for a single step."""

    kind: StepKind
    label: str
    estimated_usd: Decimal
    source: str


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)


class StepEstimator:
    """Estimates per-step cost from model catalog pricing and historical averages."""

    def __init__(
        self,
        *,
        catalog: ModelCatalog | None = None,
        baselines: dict[StepKind, Decimal] | None = None,
    ) -> None:
        self._catalog = catalog
        self._baselines: dict[StepKind, Decimal] = dict(DEFAULT_STEP_BASELINES_USD)
        if baselines:
            self._baselines.update(baselines)
        self._history_averages: dict[StepKind, Decimal] = {}

    def _get_catalog(self) -> ModelCatalog:
        if self._catalog is None:
            self._catalog = load_model_catalog()
        return self._catalog

    def calibrate_from_history(
        self, records: Sequence[HistoricalStepCost]
    ) -> dict[StepKind, Decimal]:
        """Compute per-kind mean historical cost and store for future estimates."""
        grouped: dict[StepKind, list[Decimal]] = defaultdict(list)
        for rec in records:
            if rec.actual_usd >= Decimal("0"):
                grouped[rec.kind].append(rec.actual_usd)
        for kind, values in grouped.items():
            total = sum(values, Decimal("0"))
            self._history_averages[kind] = _quantize(total / Decimal(len(values)))
        return dict(self._history_averages)

    def estimate_step(self, step: StepInput) -> StepEstimateResult:
        """Estimate cost for one step using catalog (LLM), history, or baseline."""
        units = max(1, step.units)
        if (
            step.kind == StepKind.llm
            and step.model_id
            and (step.estimated_tokens_in > 0 or step.estimated_tokens_out > 0)
        ):
            try:
                model_info = self._get_catalog().get(step.model_id)
                unit_cost_usd = model_info.calculate_cost_usd(
                    tokens_in=max(0, step.estimated_tokens_in),
                    tokens_out=max(0, step.estimated_tokens_out),
                )
                return StepEstimateResult(
                    kind=step.kind,
                    label=step.label,
                    estimated_usd=_quantize(unit_cost_usd * Decimal(units)),
                    source="catalog",
                )
            except UnknownModelError:
                pass

        if step.kind in self._history_averages:
            unit_cost = self._history_averages[step.kind]
            return StepEstimateResult(
                kind=step.kind,
                label=step.label,
                estimated_usd=_quantize(unit_cost * Decimal(units)),
                source="history",
            )

        unit_cost = self._baselines[step.kind]
        return StepEstimateResult(
            kind=step.kind,
            label=step.label,
            estimated_usd=_quantize(unit_cost * Decimal(units)),
            source="baseline",
        )

    def estimate_steps(self, steps: Sequence[StepInput]) -> list[StepEstimateResult]:
        """Estimate cost for an ordered sequence of steps."""
        return [self.estimate_step(step) for step in steps]


__all__ = [
    "DEFAULT_STEP_BASELINES_USD",
    "HistoricalStepCost",
    "StepEstimateResult",
    "StepEstimator",
    "StepInput",
    "StepKind",
]
