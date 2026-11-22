"""Unit tests for apps/worker/ingestion_worker.py."""

from __future__ import annotations

from apps.worker.ingestion_worker import IngestionJob, IngestionWorker


async def test_ingestion_worker_retries_and_routes_to_dlq() -> None:
    """Retries transient failures and routes exhausted jobs to DLQ."""
    attempts = {"j1": 0}

    async def flaky_proc(job: IngestionJob) -> None:
        if job.job_id == "j1":
            attempts["j1"] += 1
            if attempts["j1"] < 2:
                raise RuntimeError("transient error")
            return
        raise ValueError("permanent failure")

    worker = IngestionWorker(process_fn=flaky_proc, max_retries=2)
    assert await worker.handle_job(IngestionJob("j1", "d1", "u1", "k1")) is True
    assert worker.completed == ["j1"]

    assert await worker.handle_job(IngestionJob("j2", "d2", "u1", "k2")) is False
    assert len(worker.dlq) == 1 and worker.dlq[0]["job_id"] == "j2"
