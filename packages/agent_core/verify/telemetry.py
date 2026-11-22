"""Telemetry recorder for E30 verification runs, repair rounds, and accuracy.

Callers: Report builder, verification runner, observability metrics.
Constraints: Pure stdlib + pydantic + contracts; zero agent_core runtime or DB imports.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from packages.contracts.verify import CheckOutcome, VerificationRun


class TelemetryRecord(BaseModel):
    """Single recorded verification run telemetry entry."""

    model_config = ConfigDict(frozen=True)

    task_id: str
    first_pass: bool
    repair_rounds: int
    cost_usd: Decimal
    final_outcome: CheckOutcome
    human_approved: bool | None = None


class TelemetrySummary(BaseModel):
    """Aggregated verification telemetry metrics."""

    model_config = ConfigDict(frozen=True)

    total_runs: int
    first_pass_rate: float
    avg_repair_rounds: float
    total_cost_usd: Decimal
    false_pass_count: int
    false_fail_count: int
    false_pass_rate: float
    false_fail_rate: float


class VerifyTelemetryRecorder:
    """In-memory recorder for verification pass rates, repair rounds, and cost."""

    def __init__(self) -> None:
        """Initialize an empty telemetry recorder."""
        self._records: list[TelemetryRecord] = []

    def record(self, entry: TelemetryRecord) -> None:
        """Append a pre-built TelemetryRecord."""
        self._records.append(entry)

    def record_run(
        self,
        run: VerificationRun,
        *,
        human_approved: bool | None = None,
    ) -> TelemetryRecord:
        """Extract and record telemetry metrics from a VerificationRun."""
        first_pass = len(run.rounds) == 0 and run.verdict.overall == CheckOutcome.pass_
        total_cost = run.total_cost_usd
        if total_cost == Decimal("0") and run.rounds:
            total_cost = sum((r.cost_usd for r in run.rounds), start=Decimal("0"))

        entry = TelemetryRecord(
            task_id=run.task_id,
            first_pass=first_pass,
            repair_rounds=len(run.rounds),
            cost_usd=total_cost,
            final_outcome=run.verdict.overall,
            human_approved=human_approved,
        )
        self._records.append(entry)
        return entry

    def summary(self) -> TelemetrySummary:
        """Compute aggregated telemetry metrics across all recorded runs."""
        total = len(self._records)
        if total == 0:
            return TelemetrySummary(
                total_runs=0,
                first_pass_rate=0.0,
                avg_repair_rounds=0.0,
                total_cost_usd=Decimal("0"),
                false_pass_count=0,
                false_fail_count=0,
                false_pass_rate=0.0,
                false_fail_rate=0.0,
            )

        first_passes = sum(1 for r in self._records if r.first_pass)
        total_rounds = sum(r.repair_rounds for r in self._records)
        total_cost = sum((r.cost_usd for r in self._records), start=Decimal("0"))

        labeled = [r for r in self._records if r.human_approved is not None]
        false_pass = sum(
            1
            for r in labeled
            if r.final_outcome == CheckOutcome.pass_ and r.human_approved is False
        )
        false_fail = sum(
            1
            for r in labeled
            if r.final_outcome == CheckOutcome.fail and r.human_approved is True
        )
        labeled_count = len(labeled)

        return TelemetrySummary(
            total_runs=total,
            first_pass_rate=round(first_passes / total, 6),
            avg_repair_rounds=round(total_rounds / total, 6),
            total_cost_usd=total_cost,
            false_pass_count=false_pass,
            false_fail_count=false_fail,
            false_pass_rate=round(false_pass / labeled_count, 6)
            if labeled_count
            else 0.0,
            false_fail_rate=round(false_fail / labeled_count, 6)
            if labeled_count
            else 0.0,
        )


__all__ = [
    "TelemetryRecord",
    "TelemetrySummary",
    "VerifyTelemetryRecorder",
]
