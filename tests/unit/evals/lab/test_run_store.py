"""Unit tests for evals/lab/run_store.py queryable history."""

from __future__ import annotations

from pathlib import Path

from evals.lab.run_store import EvalRunRecord, RunStore


def test_run_store_queries_by_commit_model_and_suite(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs.jsonl")
    store.save(
        EvalRunRecord(
            run_id="r1",
            commit="abc111",
            model="model-a",
            suite="smoke",
            score=0.9,
            pass_rate=0.9,
            cost_usd=0.05,
            elapsed_seconds=1.2,
            trace=[{"step": 1, "action": "search"}],
        )
    )
    store.save(
        EvalRunRecord(
            run_id="r2",
            commit="abc222",
            model="model-b",
            suite="smoke",
            score=0.75,
            pass_rate=0.75,
        )
    )
    store.save(
        EvalRunRecord(
            run_id="r3",
            commit="abc111",
            model="model-a",
            suite="full",
            score=0.85,
            pass_rate=0.85,
        )
    )

    assert len(store.query(commit="abc111")) == 2
    assert len(store.query(model="model-b")) == 1
    assert len(store.query(suite="full")) == 1
    found = store.query(commit="abc111", model="model-a", suite="smoke")
    assert [r.run_id for r in found] == ["r1"]
    assert store.get("r1") is not None
    assert store.get("missing") is None
