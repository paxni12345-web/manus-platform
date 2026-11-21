"""Persistent evaluation leaderboard tracking scores per commit/prompt/model.

Callers: CI pipelines, developer CLI, unit tests.
Constraints: Pure Pydantic + stdlib JSON storage; <140 LOC; zero network calls.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from evals.report import EvalRunReport


class LeaderboardEntry(BaseModel):
    """Single recorded evaluation run on the leaderboard."""

    run_id: str
    commit: str
    prompt_version: str
    model: str
    suite: str = "all"
    pass_rate: float
    avg_cost_usd: float
    passed_tasks: int
    total_tasks: int
    recorded_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class LeaderboardDiff(BaseModel):
    """Delta between two leaderboard entries."""

    baseline_run_id: str
    candidate_run_id: str
    pass_rate_delta: float
    avg_cost_delta_usd: float


def load_leaderboard(path: Path) -> list[LeaderboardEntry]:
    """Load all leaderboard entries from a JSON file (empty list if missing)."""
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return []
    return [LeaderboardEntry.model_validate(item) for item in raw]


def record_run(
    path: Path,
    report: EvalRunReport,
    *,
    run_id: str,
    commit: str,
    prompt_version: str,
    model: str,
    suite: str = "all",
) -> LeaderboardEntry:
    """Append an EvalRunReport summary to the leaderboard JSON file."""
    entries = load_leaderboard(path)
    entry = LeaderboardEntry(
        run_id=run_id,
        commit=commit,
        prompt_version=prompt_version,
        model=model,
        suite=suite,
        pass_rate=report.pass_rate,
        avg_cost_usd=report.avg_cost_usd,
        passed_tasks=report.passed_tasks,
        total_tasks=report.total_tasks,
    )
    entries.append(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([e.model_dump() for e in entries], indent=2),
        encoding="utf-8",
    )
    return entry


def compare_entries(
    baseline: LeaderboardEntry, candidate: LeaderboardEntry
) -> LeaderboardDiff:
    """Compute pass-rate and average-cost deltas between two entries."""
    return LeaderboardDiff(
        baseline_run_id=baseline.run_id,
        candidate_run_id=candidate.run_id,
        pass_rate_delta=round(candidate.pass_rate - baseline.pass_rate, 4),
        avg_cost_delta_usd=round(candidate.avg_cost_usd - baseline.avg_cost_usd, 6),
    )
