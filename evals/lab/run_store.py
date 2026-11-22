"""Persistent eval run store with filtering by commit, model, and suite.

Callers: scripts/run_eval_matrix.py, bisect_regression.py, report_html.py, tests.
Constraints: Pure Pydantic + stdlib JSONL storage; offline-safe.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class EvalRunRecord(BaseModel):
    """Summary and trace metadata for one completed evaluation run."""

    run_id: str
    commit: str
    model: str
    suite: str
    score: float = Field(ge=0.0, le=1.0)
    pass_rate: float = Field(ge=0.0, le=1.0)
    cost_usd: float = Field(ge=0.0, default=0.0)
    elapsed_seconds: float = Field(ge=0.0, default=0.0)
    prompt_version: str = "v1"
    trace: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class RunStore:
    """Append-only JSONL run history store supporting multi-field queries."""

    def __init__(self, store_path: Path) -> None:
        self._path = store_path

    def save(self, record: EvalRunRecord) -> EvalRunRecord:
        """Append `record` to the JSONL store."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(record.model_dump_json() + "\n")
        return record

    def load_all(self) -> list[EvalRunRecord]:
        """Return all stored run records in chronological append order."""
        if not self._path.is_file():
            return []
        records: list[EvalRunRecord] = []
        for line in self._path.read_text("utf-8").splitlines():
            stripped = line.strip()
            if stripped:
                records.append(EvalRunRecord.model_validate_json(stripped))
        return records

    def get(self, run_id: str) -> EvalRunRecord | None:
        """Find the latest record matching `run_id` or return None."""
        for rec in reversed(self.load_all()):
            if rec.run_id == run_id:
                return rec
        return None

    def query(
        self,
        *,
        commit: str | None = None,
        model: str | None = None,
        suite: str | None = None,
        limit: int | None = None,
    ) -> list[EvalRunRecord]:
        """Filter stored runs by commit, model, and/or suite."""
        matches = [
            rec
            for rec in self.load_all()
            if (commit is None or rec.commit == commit)
            and (model is None or rec.model == model)
            and (suite is None or rec.suite == suite)
        ]
        if limit is not None and limit >= 0:
            return matches[-limit:] if limit > 0 else []
        return matches


__all__ = ["EvalRunRecord", "RunStore"]
