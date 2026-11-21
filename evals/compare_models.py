"""Compare multiple models on the same evaluation suite and summarize metrics.

Callers: Developer/CI CLI (`python -m evals.compare_models`), unit tests.
Constraints: Pure Pydantic + stdlib; <160 LOC; zero network in mock/replay.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from pydantic import BaseModel, Field

from evals.report import EvalRunReport
from evals.runner import EvalMode, EvalRunner, TaskExecutor


class ModelSummary(BaseModel):
    """Aggregated benchmark summary for one evaluated model."""

    model: str
    total_tasks: int
    passed_tasks: int
    pass_rate: float
    total_cost_usd: float
    avg_cost_usd: float
    avg_latency_s: float
    gate_passed: bool


class ModelComparisonReport(BaseModel):
    """Side-by-side comparison across multiple models on one suite."""

    suite: str
    mode: str
    summaries: list[ModelSummary] = Field(default_factory=list)


def summarize_model_run(model: str, report: EvalRunReport) -> ModelSummary:
    """Extract a ModelSummary from an EvalRunReport."""
    latencies = [r.elapsed_seconds for r in report.results]
    avg_lat = round(sum(latencies) / len(latencies), 4) if latencies else 0.0
    return ModelSummary(
        model=model,
        total_tasks=report.total_tasks,
        passed_tasks=report.passed_tasks,
        pass_rate=report.pass_rate,
        total_cost_usd=report.total_cost_usd,
        avg_cost_usd=report.avg_cost_usd,
        avg_latency_s=avg_lat,
        gate_passed=report.gate_passed,
    )


async def compare_models(
    models: Sequence[str],
    *,
    suite: str = "smoke",
    mode: EvalMode = "mock",
    config_path: Path = Path("evals/config.yaml"),
    tasks_dir: Path = Path("evals/tasks"),
    repo_root: Path | None = None,
    executor_factory: Callable[[str], TaskExecutor] | None = None,
) -> ModelComparisonReport:
    """Run the same suite for each model and return a ModelComparisonReport."""
    summaries: list[ModelSummary] = []
    for model in models:
        ex = executor_factory(model) if executor_factory else None
        runner = EvalRunner(
            config_path=config_path,
            tasks_dir=tasks_dir,
            repo_root=repo_root,
            executor=ex,
        )
        rep = await runner.run_suite(mode=mode, suite=suite)
        summaries.append(summarize_model_run(model, rep))
    return ModelComparisonReport(suite=suite, mode=mode, summaries=summaries)


def format_comparison_markdown(comp: ModelComparisonReport) -> str:
    """Render a ModelComparisonReport as a Markdown table."""
    lines = [
        f"# Model Comparison ({comp.suite} / {comp.mode})",
        "",
        "| Model | Passed | Pass Rate | Avg Cost ($) | Avg Latency (s) | Gate |",
        "| --- | ---: | ---: | ---: | ---: | :---: |",
    ]
    for s in comp.summaries:
        gate = "PASS" if s.gate_passed else "FAIL"
        lines.append(
            f"| {s.model} | {s.passed_tasks}/{s.total_tasks} | {s.pass_rate:.1%} | "
            f"{s.avg_cost_usd:.4f} | {s.avg_latency_s:.2f} | {gate} |"
        )
    return "\n".join(lines) + "\n"
